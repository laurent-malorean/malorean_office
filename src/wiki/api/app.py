"""API HTTP : ne fait qu'appeler les cas d'usage et traduire en JSON."""

from __future__ import annotations

import asyncio
import logging
import re
import tempfile
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles

from wiki.api.gpt import create_gpt_app
from wiki.api.mcp import MCP_PATH, create_mcp
from wiki.api.errors import install_error_handlers, parse_page_id
from wiki.api.events import ChangeHub, page_events
from wiki.api.kanbans import kanban_routes
from wiki.api.limits import BodySizeLimit
from wiki.api.mindmaps import mindmap_routes
from wiki.api.scope import key_workspace, key_workspaces, workspace_in_path_allowed
from wiki.api.security import Clock, InMemoryRevokedSessions, LoginThrottle, SessionSigner
from wiki.api.schemas import (
    PurgeIn,
    BlockEditIn,
    ChildPageIn,
    LinkMarkdownOut,
    LoginIn,
    PageOut,
    PageSummaryOut,
    PageTreeOut,
    FoundPageOut,
    MoveIn,
    OldPageOut,
    RestoreIn,
    VersionOut,
    block_out,
    ImportIn,
    WebImportOut,
    AttachmentOut,
    PropertiesOut,
    PropertyIn,
    PropertyOut,
    SearchResultOut,
    SessionOut,
    SourceIn,
    SourceOut,
    TitleIn,
    TitleOut,
    TrashEntryOut,
    WorkspaceIn,
    WorkspaceOut,
)
from wiki.application.history import Authors, OpenVersion, PageHistory, RestoreVersion, VersionRecorder
from wiki.application.ports import Accounts, ApiKey, ApiKeys, AttachmentTooLarge, History, PageChanges, RevokedSessions, WorkspaceRepository
from wiki.application.use_cases import (
    CreateChildPage,
    AttachFile,
    ImportPage,
    ImportPageAtEnd,
    ImportPdf,
    ImportPdfAtEnd,
    CreateWorkspace,
    DeletePage,
    GetBacklinks,
    EditBlocks,
    FindPages,
    GetPageSource,
    GetPageTree,
    GetWorkspace,
    ListTrash,
    LinkToPage,
    ListWorkspaces,
    MovePage,
    OpenPage,
    RemoveProperty,
    RenamePage,
    PurgeTrash,
    RestorePage,
    SavePageSource,
    SearchPages,
    SetProperty,
)


log = logging.getLogger("wiki")

SESSION_COOKIE = "wiki_session"
DEFAULT_MAX_ATTACHMENT_BYTES = 200 * 1024 * 1024
# Taille maximale d'une requête : la connexion, ouverte à tous, n'a besoin que d'un login et d'un mot de passe.
MAX_LOGIN_BYTES = 16 * 1024
MAX_REQUEST_BYTES = 10 * 1024 * 1024
MAX_SIMULTANEOUS_CHECKS = 2
ATTACHMENT_ROUTE = re.compile(r"^/api/workspaces/[^/]+/attachments/")
WRITING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
SESSION_DURATION = 12 * 3600
# Seules routes de l'API accessibles sans être connecté.
PUBLIC_ROUTES = {"/api/connexion", "/api/deconnexion", "/api/gpt/openapi.json"}


class FreshStaticFiles(StaticFiles):
    """Le front, que le navigateur revérifie à chaque chargement (réponse « inchangé » s'il est à jour) :
    après une mise à jour du wiki, la nouvelle interface est prise sans vider le cache."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(
    repository: WorkspaceRepository,
    web_dir: Path | None = None,
    *,
    accounts: Accounts,
    secret_key: str,
    api_keys: ApiKeys | None = None,
    public_url: str | None = None,
    secure_cookies: bool = False,
    revoked_sessions: RevokedSessions | None = None,
    max_attachment_bytes: int = DEFAULT_MAX_ATTACHMENT_BYTES,
    pdf_import: ImportPdf | None = None,
    page_import: ImportPage | None = None,
    page_changes: PageChanges | None = None,
    history: History | None = None,
    history_calm: float = 3.0,
    clock: Clock = time.time,
) -> FastAPI:
    revoked = revoked_sessions or InMemoryRevokedSessions()
    pdf_import_at_end = ImportPdfAtEnd(pdf_import, repository) if pdf_import else None
    page_import_at_end = ImportPageAtEnd(page_import, repository) if page_import else None
    hub = ChangeHub()
    authors = Authors()
    mcp_routes, mcp_sessions = create_mcp(repository, pdf_import_at_end, page_import_at_end)

    def read_ahead() -> None:
        """Le titre et les liens de chaque page, lus d'avance : le premier affichage n'attend pas cette lecture."""
        for workspace in repository.list_workspaces():
            try:
                repository.outline(workspace.name)
            except Exception:  # une page illisible : elle le sera aussi au premier affichage, qui le dira
                logging.getLogger("wiki").exception("lecture d'avance du workspace %s en échec", workspace.name)
        save_outlines()

    def save_outlines() -> None:
        try:
            repository.save_outlines()
        except OSError:  # disque plein, droits… : le prochain lancement relira les pages, rien de plus
            logging.getLogger("wiki").exception("résumés des pages non enregistrés")

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # À part, et sans retenir l'arrêt du wiki : sur un petit serveur, la lecture peut durer.
        threading.Thread(target=read_ahead, name="lecture-d-avance", daemon=True).start()
        tasks = []
        with hub.listen() as changes_to_record:
            if history is not None:
                tasks.append(asyncio.create_task(VersionRecorder(history, authors, history_calm).run(changes_to_record)))
            if page_changes is not None:
                tasks.append(asyncio.create_task(hub.run(page_changes)))
            try:
                async with mcp_sessions.run():
                    yield
            finally:
                for task in tasks:
                    task.cancel()
                save_outlines()

    def note_author(request: Request) -> None:
        """Une modification d'un workspace par le wiki : sa prochaine version portera ce nom."""
        if request.method in WRITING_METHODS and "workspace" in request.path_params:
            authors.note(request.path_params["workspace"], getattr(request.state, "login", "?"))

    app = FastAPI(title="Wiki", dependencies=[Depends(workspace_in_path_allowed), Depends(note_author)], lifespan=lifespan)
    sessions = SessionSigner(secret_key, SESSION_DURATION, clock)
    throttle = LoginThrottle(clock)
    checking = threading.BoundedSemaphore(MAX_SIMULTANEOUS_CHECKS)

    def body_limit(path: str) -> int | None:
        if path in PUBLIC_ROUTES:
            return MAX_LOGIN_BYTES
        if ATTACHMENT_ROUTE.match(path):
            return None  # limite propre aux pièces jointes, vérifiée par la route
        return MAX_REQUEST_BYTES

    app.add_middleware(BodySizeLimit, limit_for=body_limit)

    # --- Connexion : toute l'API est réservée aux comptes connectés et aux clés d'API ---

    @app.middleware("http")
    async def require_login(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.url.path not in PUBLIC_ROUTES:
            login = session_login(request)
            workspaces = None
            if login is None and (key := api_key(request)) is not None:
                login, workspaces = f"clé {key.name}", key.workspaces
            if login is None:
                return JSONResponse(status_code=401, content={"detail": "Connexion requise."})
            request.state.login = login
            request.state.workspaces = workspaces  # None : tous les workspaces
            if workspaces is not None and request.method in WRITING_METHODS:
                # Une IA (clé d'API) qui écrit : le workspace visé est dans le corps de la requête ; ses workspaces
                # sont tous notés (une modification hors du wiki dans la minute lui serait attribuée).
                for workspace in workspaces:
                    authors.note(workspace, login)
        return await call_next(request)

    def session_login(request: Request) -> str | None:
        """Le login d'une session valide : bien signée, pas expirée, pas fermée, et dont le compte
        existe toujours avec le même mot de passe."""
        session = sessions.read(request.cookies.get(SESSION_COOKIE))
        if session is None or revoked.is_revoked(session.id):
            return None
        return session.login if accounts.session_stamp(session.login) == session.stamp else None

    def api_key(request: Request) -> ApiKey | None:
        """Une IA s'identifie par « Authorization: Bearer <clé d'API> », ou, pour le serveur MCP,
        par la clé dans l'adresse (/api/mcp/<clé>) quand elle ne sait pas envoyer d'en-tête."""
        scheme, _, key = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer":
            key = ""
        if not key and request.url.path.startswith(f"{MCP_PATH}/"):
            key = request.url.path.removeprefix(f"{MCP_PATH}/")
        if api_keys is None or not key.strip():
            return None
        return api_keys.identify(key.strip())

    @app.post("/api/connexion")
    def log_in(body: LoginIn, request: Request, response: Response) -> SessionOut:
        address = request.client.host if request.client else "inconnue"
        if not throttle.attempt(address, body.login):
            log.warning("connexion bloquée (trop d'essais) : login %r depuis %s", body.login, address)
            raise HTTPException(status_code=429, detail="Trop d'essais : réessayez dans quelques minutes.")
        with checking:  # une vérification coûte ~16 Mo : peu à la fois, même sous une avalanche d'essais
            valid = accounts.check(body.login, body.password)
        if not valid:
            log.warning("connexion refusée : login %r depuis %s", body.login, address)
            raise HTTPException(status_code=401, detail="Identifiant ou mot de passe incorrect.")
        throttle.success(address, body.login)
        response.set_cookie(
            SESSION_COOKIE,
            sessions.issue(body.login, accounts.session_stamp(body.login)),
            max_age=SESSION_DURATION,
            httponly=True,
            samesite="lax",
            secure=secure_cookies,
        )
        return SessionOut(login=body.login)

    @app.post("/api/deconnexion", status_code=204)
    def log_out(request: Request, response: Response) -> None:
        # La session est fermée côté serveur : une copie du cookie ne vaut plus rien.
        session = sessions.read(request.cookies.get(SESSION_COOKIE))
        if session is not None:
            revoked.revoke(session.id, session.expires)
        response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax", secure=secure_cookies)

    @app.get("/api/session")
    def session(request: Request) -> SessionOut:
        return SessionOut(login=request.state.login)

    # --- Cas d'usage ---

    list_workspaces = ListWorkspaces(repository)
    get_workspace = GetWorkspace(repository)
    open_page = OpenPage(repository)
    get_page_tree = GetPageTree(repository)
    search_pages = SearchPages(repository)
    find_pages = FindPages(repository)
    get_page_source = GetPageSource(repository)
    save_page_source = SavePageSource(repository)
    rename_page = RenamePage(repository)
    set_property = SetProperty(repository)
    move_page = MovePage(repository)
    remove_property = RemoveProperty(repository)
    create_workspace = CreateWorkspace(repository)
    edit_blocks = EditBlocks(repository)
    create_child_page = CreateChildPage(repository)
    delete_page = DeletePage(repository)
    list_trash = ListTrash(repository)
    restore_page = RestorePage(repository)
    purge = PurgeTrash(repository)
    get_backlinks = GetBacklinks(repository)
    link_to_page = LinkToPage(repository)

    install_error_handlers(app)
    app.include_router(mindmap_routes(repository))
    app.include_router(kanban_routes(repository))

    @app.get("/api/workspaces")
    def workspaces(request: Request) -> list[WorkspaceOut]:
        allowed = key_workspaces(request)
        return [WorkspaceOut.of(w) for w in list_workspaces() if allowed is None or w.name in allowed]

    @app.post("/api/workspaces", status_code=201)
    def new_workspace(body: WorkspaceIn, request: Request) -> WorkspaceOut:
        if key_workspace(request) is not None:
            raise HTTPException(status_code=403, detail="Une clé d'API ne peut pas créer de workspace.")
        return WorkspaceOut.of(create_workspace(body.name))

    @app.get("/api/workspaces/{workspace}")
    def workspace(workspace: str) -> WorkspaceOut:
        return WorkspaceOut.of(get_workspace(workspace))

    @app.get("/api/workspaces/{workspace}/search")
    def search(workspace: str, q: str = "") -> list[SearchResultOut]:
        return [SearchResultOut.of(m) for m in search_pages(workspace, q)]

    @app.get("/api/workspaces/{workspace}/find")
    def find(workspace: str, q: str = "", limit: int = FindPages.LIMIT, in_path: bool = True) -> list[FoundPageOut]:
        """Pages par titre (et par celui de leurs pages parentes, sauf in_path=false), pour en choisir une (lien,
        déplacement) sans charger toute l'arborescence."""
        found = find_pages(workspace, q, min(limit, 100), in_path)
        return [FoundPageOut(id=str(p.id), title=p.title, path=p.path) for p in found]

    @app.get("/api/workspaces/{workspace}/tree")
    def tree(workspace: str, open: list[str] | None = Query(None)) -> PageTreeOut:
        """Toute l'arborescence ; avec open (répété), seules ces pages montrent leurs sous-pages."""
        branches = None if open is None else [parse_page_id(page_id) for page_id in open]
        return PageTreeOut.of(get_page_tree(workspace, branches))

    @app.get("/api/workspaces/{workspace}/pages/{page_id:path}", response_model_exclude_none=True)
    def page(workspace: str, page_id: str) -> PageOut:
        return PageOut.of(open_page(workspace, parse_page_id(page_id)))

    @app.get("/api/workspaces/{workspace}/download/{page_id:path}")
    def download(workspace: str, page_id: str) -> Response:
        """Le fichier Markdown de la page, à enregistrer (titre et propriétés compris, sans les sous-pages)."""
        page = parse_page_id(page_id)
        return Response(
            repository.read_file(workspace, page),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename*=utf-8''{quote(page.segments[-1])}.md"},
        )

    @app.get("/api/workspaces/{workspace}/source/{page_id:path}")
    def source(workspace: str, page_id: str) -> SourceOut:
        return SourceOut.of(get_page_source(workspace, parse_page_id(page_id)))

    @app.put("/api/workspaces/{workspace}/source/{page_id:path}")
    def save_source(workspace: str, page_id: str, body: SourceIn) -> SourceOut:
        return SourceOut.of(save_page_source(workspace, parse_page_id(page_id), body.markdown, body.version))

    @app.post("/api/workspaces/{workspace}/blocks/{page_id:path}", response_model_exclude_none=True)
    def edit_page_blocks(workspace: str, page_id: str, body: BlockEditIn) -> PageOut:
        return PageOut.of(edit_blocks(workspace, parse_page_id(page_id), body.version, body.command()))

    @app.post("/api/workspaces/{workspace}/children/{page_id:path}", status_code=201)
    def new_child_page(workspace: str, page_id: str, body: ChildPageIn) -> PageSummaryOut:
        child = create_child_page(workspace, parse_page_id(page_id), body.title, body.position, body.version)
        return PageSummaryOut.of(child)

    @app.post("/api/workspaces/{workspace}/imports/{page_id:path}", status_code=201)
    def import_pdf(workspace: str, page_id: str, body: ImportIn) -> PageSummaryOut:
        """Page « source, Raw, Transcript » créée depuis l'adresse d'un PDF, à un endroit de la page."""
        if pdf_import is None:
            raise HTTPException(status_code=503, detail="L'import de PDF n'est pas disponible.")
        child = pdf_import(workspace, parse_page_id(page_id), body.url, body.title, body.position, body.version)
        return PageSummaryOut.of(child)

    @app.post("/api/workspaces/{workspace}/web-imports/{page_id:path}", status_code=201)
    def import_web_page(workspace: str, page_id: str, body: ImportIn) -> WebImportOut:
        """Page créée depuis une adresse (page web, ou PDF reconnu), à un endroit de la page ; dit si son contenu
        a pu être récupéré."""
        if page_import is None:
            raise HTTPException(status_code=503, detail="L'import de pages n'est pas disponible.")
        result = page_import(workspace, parse_page_id(page_id), body.url, body.title, body.position, body.version)
        return WebImportOut(
            id=str(result.page.id), title=result.page.title,
            content_imported=result.content_imported, reason=result.reason, pending=result.pending,
        )

    @app.get("/api/workspaces/{workspace}/events")
    def events(workspace: str, request: Request) -> StreamingResponse:
        """Les pages du workspace qui changent, au fur et à mesure (« server-sent events »)."""
        return StreamingResponse(
            page_events(hub, workspace, request),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # --- Historique ---

    @app.get("/api/workspaces/{workspace}/history/{page_id:path}")
    def page_history(workspace: str, page_id: str) -> list[VersionOut]:
        if history is None:
            return []
        versions = PageHistory(repository, history)(workspace, parse_page_id(page_id))
        return [VersionOut(id=v.id, date=v.date, author=v.author, message=v.message) for v in versions]

    @app.get("/api/workspaces/{workspace}/versions/{version_id}/{page_id:path}", response_model_exclude_none=True)
    def old_version(workspace: str, version_id: str, page_id: str) -> OldPageOut:
        if history is None:
            raise HTTPException(status_code=404, detail="Pas d'historique.")
        page = OpenVersion(repository, history)(workspace, parse_page_id(page_id), version_id)
        return OldPageOut(
            title=page.title,
            properties=[PropertyOut.of(p) for p in page.properties],
            blocks=[block_out(b) for b in page.blocks],
        )

    @app.post("/api/workspaces/{workspace}/versions/{version_id}/restore/{page_id:path}")
    def restore_version(workspace: str, version_id: str, page_id: str, body: RestoreIn) -> SourceOut:
        if history is None:
            raise HTTPException(status_code=404, detail="Pas d'historique.")
        return SourceOut.of(RestoreVersion(repository, history)(workspace, parse_page_id(page_id), version_id, body.version))

    @app.post("/api/workspaces/{workspace}/move/{page_id:path}")
    def move(workspace: str, page_id: str, body: MoveIn) -> PageSummaryOut:
        """Range la page sous une autre ; son bloc passe à la fin de la nouvelle page parente."""
        return PageSummaryOut.of(move_page(workspace, parse_page_id(page_id), parse_page_id(body.parent)))

    @app.delete("/api/workspaces/{workspace}/pages/{page_id:path}")
    def delete(workspace: str, page_id: str) -> TrashEntryOut:
        return TrashEntryOut.of(delete_page(workspace, parse_page_id(page_id)))

    @app.get("/api/workspaces/{workspace}/trash")
    def trash(workspace: str) -> list[TrashEntryOut]:
        return [TrashEntryOut.of(e) for e in list_trash(workspace)]

    @app.post("/api/workspaces/{workspace}/trash/purge", status_code=204)
    def purge_trash(workspace: str, body: PurgeIn, request: Request) -> None:
        # Irréversible depuis le wiki : réservé aux personnes, jamais à une IA (clé d'API).
        if key_workspace(request) is not None:
            raise HTTPException(status_code=403, detail="Suppression définitive possible seulement depuis le wiki.")
        purge(workspace, body.ids)

    @app.post("/api/workspaces/{workspace}/trash/{entry_id}/restore")
    def restore(workspace: str, entry_id: str) -> PageSummaryOut:
        page_id = restore_page(workspace, entry_id)
        return PageSummaryOut.of(open_page(workspace, page_id).page.summary)

    @app.get("/api/workspaces/{workspace}/backlinks/{page_id:path}")
    def backlinks(workspace: str, page_id: str) -> list[PageSummaryOut]:
        return [PageSummaryOut.of(s) for s in get_backlinks(workspace, parse_page_id(page_id))]

    @app.get("/api/workspaces/{workspace}/link/{page_id:path}")
    def link(workspace: str, page_id: str, target: str) -> LinkMarkdownOut:
        return LinkMarkdownOut(markdown=link_to_page(workspace, parse_page_id(page_id), parse_page_id(target)))

    @app.put("/api/workspaces/{workspace}/properties/{page_id:path}")
    def change_property(workspace: str, page_id: str, body: PropertyIn) -> PropertiesOut:
        """Ajoute ou change une propriété texte ; value à null la retire."""
        page = parse_page_id(page_id)
        if body.value is None:
            source = remove_property(workspace, page, body.name, body.version)
        else:
            source = set_property(workspace, page, body.name, body.value, body.version)
        properties = open_page(workspace, page).page.properties
        return PropertiesOut(properties=[PropertyOut.of(p) for p in properties], version=source.version)

    # --- Pièces jointes ---

    attach_file = AttachFile(repository, max_attachment_bytes)

    @app.post("/api/workspaces/{workspace}/attachments/{page_id:path}", status_code=201)
    async def attach(workspace: str, page_id: str, name: str, position: int, version: str, request: Request) -> AttachmentOut:
        """Le fichier est le corps de la requête ; reçu au fil de l'eau dans un fichier temporaire."""
        page = parse_page_id(page_id)
        declared = int(request.headers.get("content-length") or 0)
        if declared > max_attachment_bytes:
            raise AttachmentTooLarge(name)
        with tempfile.SpooledTemporaryFile(max_size=1 << 20) as content:
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > max_attachment_bytes:
                    raise AttachmentTooLarge(name)
                content.write(chunk)
            content.seek(0)
            path = await run_in_threadpool(attach_file, workspace, page, name, content, position, version)
        return AttachmentOut(path=path)

    @app.get("/api/workspaces/{workspace}/files/{path:path}")
    def open_file(workspace: str, path: str) -> FileResponse:
        file = repository.attachment_file(workspace, path)
        return FileResponse(
            file,
            content_disposition_type="inline",
            filename=file.name,
            # Un fichier piégé (page HTML, image SVG…) ne peut rien exécuter dans le wiki.
            headers={"Content-Security-Policy": "sandbox", "X-Content-Type-Options": "nosniff"},
        )

    @app.put("/api/workspaces/{workspace}/title/{page_id:path}")
    def rename(workspace: str, page_id: str, body: TitleIn) -> TitleOut:
        source = rename_page(workspace, parse_page_id(page_id), body.title, body.version)
        return TitleOut(title=open_page(workspace, parse_page_id(page_id)).page.title, version=source.version)

    # Routes pour un GPT de ChatGPT (Actions), sous la même protection.
    app.mount("/api/gpt", create_gpt_app(repository, public_url, pdf_import_at_end, page_import_at_end))

    # Serveur MCP (plugin ChatGPT, Claude…), sous la même protection.
    app.router.routes.extend(mcp_routes)

    if web_dir is not None:
        app.mount("/", FreshStaticFiles(directory=web_dir, html=True), name="web")

    return app

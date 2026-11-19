"""Assemblage de l'API HTTP : connexion (sessions, clés d'API), limites, cycle de vie (lecture d'avance, historique,
mise à jour en direct, serveur MCP) ; les routes sont rangées par sujet (pages, corbeille, historique, pièces jointes,
cartes mentales, Kanban), chacune n'appelant que des cas d'usage."""

from __future__ import annotations

import asyncio
import logging
import re
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from wiki.api.attachments import attachment_routes
from wiki.api.errors import install_error_handlers
from wiki.api.events import ChangeHub
from wiki.api.history import history_routes
from wiki.api.crm import crm_routes
from wiki.application.crm import FinishIntents
from wiki.api.kanbans import kanban_routes
from wiki.api.limits import BodySizeLimit
from wiki.api.mcp import MCP_PATH, create_mcp
from wiki.api.mindmaps import mindmap_routes
from wiki.api.pages import page_routes
from wiki.api.schemas import LoginIn, SessionOut
from wiki.api.scope import workspace_in_path_allowed
from wiki.api.security import Clock, InMemoryRevokedSessions, LoginThrottle, SessionSigner
from wiki.api.trash import trash_routes
from wiki.application.history import RecordedWrites, VersionRecorder, current_author
from wiki.application.ports import Accounts, ApiKey, ApiKeys, History, PageChange, PageChanges, RevokedSessions, WorkspaceRepository
from wiki.application.imports import ImportPage, ImportPageAtEnd, ImportPdf, ImportPdfAtEnd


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
PUBLIC_ROUTES = {"/api/connexion", "/api/deconnexion"}


# Les pages du wiki ne chargent que ce qui vient de lui ; les styles posés sur les éléments (barre d'avancement,
# retrait de l'arborescence) et les images data: (export de la carte mentale en PNG) sont permis.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
)


def cross_site(request: Request) -> bool:
    """La requête vient-elle d'un autre site ? D'après Sec-Fetch-Site (donné par le navigateur), sinon d'après Origin ;
    sans l'un ni l'autre (une IA, un outil), non."""
    site = request.headers.get("sec-fetch-site")
    if site:
        return site not in ("same-origin", "none")
    origin = request.headers.get("origin")
    return bool(origin) and urlsplit(origin).netloc != request.headers.get("host", "")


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
    # Chaque écriture faite par le wiki est signalée, avec son auteur, à l'enregistrement des versions (une fois lancé).
    recording: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[PageChange]]] = []

    def report_write(workspace: str, page, author: str) -> None:
        for loop, queue in recording:
            loop.call_soon_threadsafe(queue.put_nowait, PageChange(workspace, page, author))

    repository = RecordedWrites(repository, report_write)
    pdf_import_at_end = ImportPdfAtEnd(pdf_import, repository) if pdf_import else None
    page_import_at_end = ImportPageAtEnd(page_import, repository) if page_import else None
    hub = ChangeHub()
    mcp_routes, mcp_sessions = create_mcp(repository, pdf_import_at_end, page_import_at_end)

    def read_ahead() -> None:
        """Les index (liens, texte) de chaque workspace, lus d'avance : le premier affichage n'attend pas cette lecture."""
        for workspace in repository.list_workspaces():
            try:
                repository.prepare(workspace.name)
                FinishIntents(repository)(workspace.name)  # un geste du CRM interrompu par un arrêt du wiki
            except Exception:  # une page illisible : elle le sera aussi au premier affichage, qui le dira
                logging.getLogger("wiki").exception("lecture d'avance du workspace %s en échec", workspace.name)
        save_indexes()

    def save_indexes() -> None:
        try:
            repository.save_indexes()
        except OSError:  # disque plein, droits… : le prochain lancement relira les pages, rien de plus
            logging.getLogger("wiki").exception("index des pages non enregistrés")

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # À part, et sans retenir l'arrêt du wiki : sur un petit serveur, la lecture peut durer.
        threading.Thread(target=read_ahead, name="lecture-d-avance", daemon=True).start()
        tasks = []
        with hub.listen() as changes_to_record:
            if history is not None:
                recording.append((asyncio.get_running_loop(), changes_to_record))
                tasks.append(asyncio.create_task(VersionRecorder(history, history_calm).run(changes_to_record)))
            if page_changes is not None:
                tasks.append(asyncio.create_task(hub.run(page_changes)))
            try:
                async with mcp_sessions.run():
                    yield
            finally:
                recording.clear()
                for task in tasks:
                    task.cancel()
                save_indexes()

    app = FastAPI(title="Wiki", dependencies=[Depends(workspace_in_path_allowed)], lifespan=lifespan)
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
        if request.url.path.startswith("/api/") and request.method in WRITING_METHODS and cross_site(request):
            # Une écriture venue d'un autre site, avec le cookie de la personne : refusée. Une IA, elle, s'identifie
            # par sa clé, qu'une page d'un autre site ne peut pas joindre à son insu.
            if request.cookies.get(SESSION_COOKIE) is not None or api_key(request) is None:
                return JSONResponse(status_code=403, content={"detail": "Requête venue d'un autre site : refusée."})
        if request.url.path.startswith("/api/") and request.url.path not in PUBLIC_ROUTES:
            login = session_login(request)
            workspaces = None
            if login is None and (key := api_key(request)) is not None:
                login, workspaces = f"clé {key.name}", key.workspaces
            if login is None:
                return JSONResponse(status_code=401, content={"detail": "Connexion requise."})
            request.state.login = login
            request.state.workspaces = workspaces  # None : tous les workspaces
            current_author.set(login)  # l'auteur des écritures de cette requête
        return await call_next(request)

    # En-têtes de sécurité sur toutes les réponses : le wiki ne s'affiche pas dans le cadre d'un autre site, et ses
    # pages ne chargent que ce qui vient de lui. Une réponse qui a déjà les siens (pièce jointe : sandbox) les garde.
    security_headers = {
        "Content-Security-Policy": CONTENT_SECURITY_POLICY,
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
    }

    def over_https(request: Request) -> bool:
        """Reçue en HTTPS (directement, ou par le relais local qui le dit : X-Forwarded-Proto), ou le réglage
        WIKI_SECURE_COOKIES : le cookie est réservé au HTTPS et le navigateur y reste, sans dépendre d'un oubli."""
        return secure_cookies or request.url.scheme == "https"

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        for name, value in security_headers.items():
            response.headers.setdefault(name, value)
        if over_https(request):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response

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
            secure=over_https(request),
        )
        return SessionOut(login=body.login)

    @app.post("/api/deconnexion", status_code=204)
    def log_out(request: Request, response: Response) -> None:
        # La session est fermée côté serveur : une copie du cookie ne vaut plus rien.
        session = sessions.read(request.cookies.get(SESSION_COOKIE))
        if session is not None:
            revoked.revoke(session.id, session.expires)
        response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax", secure=over_https(request))

    @app.get("/api/session")
    def session(request: Request) -> SessionOut:
        return SessionOut(login=request.state.login)

    install_error_handlers(app)
    app.include_router(mindmap_routes(repository))
    app.include_router(kanban_routes(repository))
    app.include_router(crm_routes(repository))
    app.include_router(page_routes(repository, hub, pdf_import, page_import))
    app.include_router(history_routes(repository, history))
    app.include_router(trash_routes(repository))
    app.include_router(attachment_routes(repository, max_attachment_bytes))

    # Serveur MCP (plugin ChatGPT, Claude…), sous la même protection.
    app.router.routes.extend(mcp_routes)

    if web_dir is not None:
        app.mount("/", FreshStaticFiles(directory=web_dir, html=True), name="web")

    return app

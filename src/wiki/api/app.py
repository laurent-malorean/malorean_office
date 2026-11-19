"""API HTTP : ne fait qu'appeler les cas d'usage et traduire en JSON."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from wiki.api.security import Clock, LoginThrottle, SessionSigner
from wiki.api.schemas import (
    BlockEditIn,
    ChildPageIn,
    LinkMarkdownOut,
    LoginIn,
    PageOut,
    PageSummaryOut,
    PageTreeOut,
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
from wiki.application.ports import (
    Accounts,
    AlreadyExists,
    InvalidWorkspace,
    PageNotFound,
    TrashEntryNotFound,
    VersionConflict,
    WorkspaceNotFound,
    WorkspaceRepository,
)
from wiki.application.use_cases import (
    CreateChildPage,
    CreateWorkspace,
    DeletePage,
    GetBacklinks,
    EditBlocks,
    GetPageSource,
    GetPageTree,
    GetWorkspace,
    ListTrash,
    LinkToPage,
    ListWorkspaces,
    OpenPage,
    RenamePage,
    RestorePage,
    SavePageSource,
    SearchPages,
)
from wiki.domain.editing import InvalidBlockPosition
from wiki.domain.model import CannotDeleteMainPage, InvalidPageId, InvalidTitle, PageId


SESSION_COOKIE = "wiki_session"
SESSION_DURATION = 12 * 3600
# Seules routes de l'API accessibles sans être connecté.
PUBLIC_ROUTES = {"/api/connexion", "/api/deconnexion"}


def create_app(
    repository: WorkspaceRepository,
    web_dir: Path | None = None,
    *,
    accounts: Accounts,
    secret_key: str,
    secure_cookies: bool = False,
    clock: Clock = time.time,
) -> FastAPI:
    app = FastAPI(title="Wiki")
    sessions = SessionSigner(secret_key, SESSION_DURATION, clock)
    throttle = LoginThrottle(clock)

    # --- Connexion : toute l'API est réservée aux comptes connectés ---

    @app.middleware("http")
    async def require_login(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.url.path not in PUBLIC_ROUTES:
            login = sessions.read(request.cookies.get(SESSION_COOKIE))
            if login is None:
                return JSONResponse(status_code=401, content={"detail": "Connexion requise."})
            request.state.login = login
        return await call_next(request)

    @app.post("/api/connexion")
    def log_in(body: LoginIn, request: Request, response: Response) -> SessionOut:
        address = request.client.host if request.client else "inconnue"
        if throttle.blocked(address):
            raise HTTPException(status_code=429, detail="Trop d'essais : réessayez dans quelques minutes.")
        if not accounts.check(body.login, body.password):
            throttle.failure(address)
            raise HTTPException(status_code=401, detail="Identifiant ou mot de passe incorrect.")
        throttle.success(address)
        response.set_cookie(
            SESSION_COOKIE,
            sessions.issue(body.login),
            max_age=SESSION_DURATION,
            httponly=True,
            samesite="lax",
            secure=secure_cookies,
        )
        return SessionOut(login=body.login)

    @app.post("/api/deconnexion", status_code=204)
    def log_out(response: Response) -> None:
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
    get_page_source = GetPageSource(repository)
    save_page_source = SavePageSource(repository)
    rename_page = RenamePage(repository)
    create_workspace = CreateWorkspace(repository)
    edit_blocks = EditBlocks(repository)
    create_child_page = CreateChildPage(repository)
    delete_page = DeletePage(repository)
    list_trash = ListTrash(repository)
    restore_page = RestorePage(repository)
    get_backlinks = GetBacklinks(repository)
    link_to_page = LinkToPage(repository)

    @app.exception_handler(WorkspaceNotFound)
    @app.exception_handler(PageNotFound)
    def not_found(_: Request, error: LookupError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": f"introuvable : {error}"})

    @app.exception_handler(VersionConflict)
    def version_conflict(_: Request, error: VersionConflict) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": "La page a été modifiée entre-temps : rechargez-la avant d'enregistrer."},
        )

    @app.exception_handler(AlreadyExists)
    def already_exists(_: Request, error: AlreadyExists) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": f"« {error} » existe déjà à cet endroit."})

    @app.exception_handler(InvalidTitle)
    def invalid_title(_: Request, error: InvalidTitle) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": f"titre invalide : {error}"})

    @app.exception_handler(TrashEntryNotFound)
    def trash_entry_not_found(_: Request, error: TrashEntryNotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": f"introuvable dans la corbeille : {error}"})

    @app.exception_handler(CannotDeleteMainPage)
    def cannot_delete_main_page(_: Request, error: CannotDeleteMainPage) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": "La page principale ne peut pas être supprimée."})

    @app.exception_handler(InvalidBlockPosition)
    def invalid_block_position(_: Request, error: InvalidBlockPosition) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(error)})

    @app.exception_handler(InvalidWorkspace)
    def invalid_workspace(_: Request, error: InvalidWorkspace) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": f"workspace invalide : {error}"})

    @app.get("/api/workspaces")
    def workspaces() -> list[WorkspaceOut]:
        return [WorkspaceOut.of(w) for w in list_workspaces()]

    @app.post("/api/workspaces", status_code=201)
    def new_workspace(body: WorkspaceIn) -> WorkspaceOut:
        return WorkspaceOut.of(create_workspace(body.name))

    @app.get("/api/workspaces/{workspace}")
    def workspace(workspace: str) -> WorkspaceOut:
        return WorkspaceOut.of(get_workspace(workspace))

    @app.get("/api/workspaces/{workspace}/search")
    def search(workspace: str, q: str = "") -> list[SearchResultOut]:
        return [SearchResultOut.of(m) for m in search_pages(workspace, q)]

    @app.get("/api/workspaces/{workspace}/tree")
    def tree(workspace: str) -> PageTreeOut:
        return PageTreeOut.of(get_page_tree(workspace))

    @app.get("/api/workspaces/{workspace}/pages/{page_id:path}", response_model_exclude_none=True)
    def page(workspace: str, page_id: str) -> PageOut:
        return PageOut.of(open_page(workspace, _page_id(page_id)))

    @app.get("/api/workspaces/{workspace}/source/{page_id:path}")
    def source(workspace: str, page_id: str) -> SourceOut:
        return SourceOut.of(get_page_source(workspace, _page_id(page_id)))

    @app.put("/api/workspaces/{workspace}/source/{page_id:path}")
    def save_source(workspace: str, page_id: str, body: SourceIn) -> SourceOut:
        return SourceOut.of(save_page_source(workspace, _page_id(page_id), body.markdown, body.version))

    @app.post("/api/workspaces/{workspace}/blocks/{page_id:path}", response_model_exclude_none=True)
    def edit_page_blocks(workspace: str, page_id: str, body: BlockEditIn) -> PageOut:
        return PageOut.of(edit_blocks(workspace, _page_id(page_id), body.version, body.command()))

    @app.post("/api/workspaces/{workspace}/children/{page_id:path}", status_code=201)
    def new_child_page(workspace: str, page_id: str, body: ChildPageIn) -> PageSummaryOut:
        child = create_child_page(workspace, _page_id(page_id), body.title, body.position, body.version)
        return PageSummaryOut.of(child)

    @app.delete("/api/workspaces/{workspace}/pages/{page_id:path}")
    def delete(workspace: str, page_id: str) -> TrashEntryOut:
        return TrashEntryOut.of(delete_page(workspace, _page_id(page_id)))

    @app.get("/api/workspaces/{workspace}/trash")
    def trash(workspace: str) -> list[TrashEntryOut]:
        return [TrashEntryOut.of(e) for e in list_trash(workspace)]

    @app.post("/api/workspaces/{workspace}/trash/{entry_id}/restore")
    def restore(workspace: str, entry_id: str) -> PageSummaryOut:
        page_id = restore_page(workspace, entry_id)
        return PageSummaryOut.of(open_page(workspace, page_id).page.summary)

    @app.get("/api/workspaces/{workspace}/backlinks/{page_id:path}")
    def backlinks(workspace: str, page_id: str) -> list[PageSummaryOut]:
        return [PageSummaryOut.of(s) for s in get_backlinks(workspace, _page_id(page_id))]

    @app.get("/api/workspaces/{workspace}/link/{page_id:path}")
    def link(workspace: str, page_id: str, target: str) -> LinkMarkdownOut:
        return LinkMarkdownOut(markdown=link_to_page(workspace, _page_id(page_id), _page_id(target)))

    @app.put("/api/workspaces/{workspace}/title/{page_id:path}")
    def rename(workspace: str, page_id: str, body: TitleIn) -> TitleOut:
        source = rename_page(workspace, _page_id(page_id), body.title, body.version)
        return TitleOut(title=open_page(workspace, _page_id(page_id)).page.title, version=source.version)

    def _page_id(raw: str) -> PageId:
        try:
            return PageId.parse(raw)
        except InvalidPageId:
            raise HTTPException(status_code=404, detail=f"introuvable : {raw}") from None

    if web_dir is not None:
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")

    return app

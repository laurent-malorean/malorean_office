"""API HTTP : ne fait qu'appeler les cas d'usage et traduire en JSON."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from wiki.api.schemas import (
    BlockEditIn,
    ChildPageIn,
    PageOut,
    PageSummaryOut,
    PageTreeOut,
    SearchResultOut,
    SourceIn,
    SourceOut,
    TitleIn,
    TitleOut,
    WorkspaceIn,
    WorkspaceOut,
)
from wiki.application.ports import (
    AlreadyExists,
    InvalidWorkspace,
    PageNotFound,
    VersionConflict,
    WorkspaceNotFound,
    WorkspaceRepository,
)
from wiki.application.use_cases import (
    CreateChildPage,
    CreateWorkspace,
    EditBlocks,
    GetPageSource,
    GetPageTree,
    GetWorkspace,
    ListWorkspaces,
    OpenPage,
    RenamePage,
    SavePageSource,
    SearchPages,
)
from wiki.domain.editing import InvalidBlockPosition
from wiki.domain.model import InvalidPageId, InvalidTitle, PageId


def create_app(repository: WorkspaceRepository, web_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="Wiki")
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

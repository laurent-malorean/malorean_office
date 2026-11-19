"""API HTTP : ne fait qu'appeler les cas d'usage et traduire en JSON."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from wiki.api.schemas import PageOut, PageTreeOut, SearchResultOut, WorkspaceOut
from wiki.application.ports import InvalidWorkspace, PageNotFound, WorkspaceNotFound, WorkspaceRepository
from wiki.application.use_cases import GetPageTree, GetWorkspace, ListWorkspaces, OpenPage, SearchPages
from wiki.domain.model import InvalidPageId, PageId


def create_app(repository: WorkspaceRepository, web_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="Wiki")
    list_workspaces = ListWorkspaces(repository)
    get_workspace = GetWorkspace(repository)
    open_page = OpenPage(repository)
    get_page_tree = GetPageTree(repository)
    search_pages = SearchPages(repository)

    @app.exception_handler(WorkspaceNotFound)
    @app.exception_handler(PageNotFound)
    def not_found(_: Request, error: LookupError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": f"introuvable : {error}"})

    @app.exception_handler(InvalidWorkspace)
    def invalid_workspace(_: Request, error: InvalidWorkspace) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": f"workspace invalide : {error}"})

    @app.get("/api/workspaces")
    def workspaces() -> list[WorkspaceOut]:
        return [WorkspaceOut.of(w) for w in list_workspaces()]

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
        try:
            parsed = PageId.parse(page_id)
        except InvalidPageId:
            raise HTTPException(status_code=404, detail=f"introuvable : {page_id}") from None
        return PageOut.of(open_page(workspace, parsed))

    if web_dir is not None:
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")

    return app

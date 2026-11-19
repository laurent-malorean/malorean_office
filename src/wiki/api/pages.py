"""Routes des pages : workspaces, recherche, arborescence, lecture, écriture (Markdown, blocs, titre, propriétés),
création, import, déplacement, liens, mise à jour en direct."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse

from wiki.api.errors import parse_page_id
from wiki.api.events import ChangeHub, page_events
from wiki.api.scope import key_workspace, key_workspaces
from wiki.api.schemas import (
    ConfigOut,
    BlockEditIn,
    BranchOut,
    ChildPageIn,
    MonthlyPlanIn,
    FoundPageOut,
    ImportIn,
    LinkMarkdownOut,
    MoveIn,
    PageOut,
    PageSummaryOut,
    PageTreeOut,
    PropertiesOut,
    PropertyIn,
    PropertyOut,
    SearchResultOut,
    SourceIn,
    SourceOut,
    TitleIn,
    TitleOut,
    WebImportOut,
    WorkspaceIn,
    WorkspaceOut,
)
from wiki.application.ports import WorkspaceRepository
from wiki.domain.model import CALLOUT_KINDS, CANVAS_COLORS
from wiki.domain.search import query_words
from wiki.application.imports import ImportPage, ImportPdf
from wiki.application.planning import CreateMonthlyPlan
from wiki.application.reading import (
    GetBranch,
    FindPages,
    GetBacklinks,
    GetPageSource,
    GetPageTree,
    GetWorkspace,
    ListWorkspaces,
    OpenPage,
    SearchPages,
)
from wiki.application.writing import (
    CreateChildPage,
    CreateWorkspace,
    EditBlocks,
    LinkToPage,
    MovePage,
    RemoveProperty,
    RenamePage,
    SavePageSource,
    SetProperty,
)


def _navigation_routes(repository: WorkspaceRepository) -> APIRouter:
    """Les workspaces, la recherche et l'arborescence : comment on s'y retrouve."""
    router = APIRouter()
    list_workspaces = ListWorkspaces(repository)
    get_workspace = GetWorkspace(repository)
    get_page_tree = GetPageTree(repository)
    get_branch = GetBranch(repository)
    search_pages = SearchPages(repository)
    find_pages = FindPages(repository)
    create_workspace = CreateWorkspace(repository)

    @router.get("/api/workspaces")
    def workspaces(request: Request) -> list[WorkspaceOut]:
        allowed = key_workspaces(request)
        return [WorkspaceOut.of(w) for w in list_workspaces() if allowed is None or w.name in allowed]

    @router.post("/api/workspaces", status_code=201)
    def new_workspace(body: WorkspaceIn, request: Request) -> WorkspaceOut:
        if key_workspace(request) is not None:
            raise HTTPException(status_code=403, detail="Une clé d'API ne peut pas créer de workspace.")
        return WorkspaceOut.of(create_workspace(body.name))

    @router.get("/api/workspaces/{workspace}")
    def workspace(workspace: str) -> WorkspaceOut:
        return WorkspaceOut.of(get_workspace(workspace))

    @router.get("/api/workspaces/{workspace}/search")
    def search(workspace: str, q: str = "") -> list[SearchResultOut]:
        return [SearchResultOut.of(m, query_words(q)) for m in search_pages(workspace, q)]

    @router.get("/api/config")
    def config() -> ConfigOut:
        """Les listes du wiki que l'interface lit au lieu de les recopier : couleurs des canevas, types de callout."""
        return ConfigOut(colors=list(CANVAS_COLORS), callout_kinds=list(CALLOUT_KINDS))

    @router.get("/api/workspaces/{workspace}/find")
    def find(workspace: str, q: str = "", limit: int = FindPages.LIMIT, in_path: bool = True) -> list[FoundPageOut]:
        """Pages par titre (et par celui de leurs pages parentes, sauf in_path=false), pour en choisir une (lien,
        déplacement) sans charger toute l'arborescence."""
        found = find_pages(workspace, q, min(limit, 100), in_path)
        return [FoundPageOut(id=str(p.id), title=p.title, path=p.path) for p in found]

    @router.get("/api/workspaces/{workspace}/tree")
    def tree(workspace: str, open: list[str] | None = Query(None)) -> PageTreeOut:
        """Toute l'arborescence ; avec open (répété), seules ces pages montrent leurs sous-pages."""
        branches = None if open is None else [parse_page_id(page_id) for page_id in open]
        return PageTreeOut.of(get_page_tree(workspace, branches))

    @router.get("/api/workspaces/{workspace}/branch/{page_id:path}")
    def branch(workspace: str, page_id: str) -> BranchOut:
        """Une branche de l'arborescence de la barre latérale : les sous-pages de la page qui ont elles-mêmes des
        sous-pages. Déplier une page ne demande que sa branche."""
        return BranchOut.of(get_branch(workspace, parse_page_id(page_id)))

    return router



def _reading_routes(repository: WorkspaceRepository) -> APIRouter:
    """Lire une page et remplacer son Markdown, ou la modifier bloc par bloc."""
    router = APIRouter()
    open_page = OpenPage(repository)
    get_page_source = GetPageSource(repository)
    save_page_source = SavePageSource(repository)
    edit_blocks = EditBlocks(repository)

    @router.get("/api/workspaces/{workspace}/pages/{page_id:path}", response_model_exclude_none=True)
    def page(workspace: str, page_id: str) -> PageOut:
        return PageOut.of(open_page(workspace, parse_page_id(page_id)))

    @router.get("/api/workspaces/{workspace}/download/{page_id:path}")
    def download(workspace: str, page_id: str) -> Response:
        """Le fichier Markdown de la page, à enregistrer (titre et propriétés compris, sans les sous-pages)."""
        page = parse_page_id(page_id)
        return Response(
            repository.read_file(workspace, page),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename*=utf-8''{quote(page.segments[-1])}.md"},
        )

    @router.get("/api/workspaces/{workspace}/source/{page_id:path}")
    def source(workspace: str, page_id: str) -> SourceOut:
        return SourceOut.of(get_page_source(workspace, parse_page_id(page_id)))

    @router.put("/api/workspaces/{workspace}/source/{page_id:path}")
    def save_source(workspace: str, page_id: str, body: SourceIn, request: Request) -> SourceOut:
        return SourceOut.of(save_page_source(workspace, parse_page_id(page_id), body.markdown, body.version, request.state.login))

    @router.post("/api/workspaces/{workspace}/blocks/{page_id:path}", response_model_exclude_none=True)
    def edit_page_blocks(workspace: str, page_id: str, body: BlockEditIn) -> PageOut:
        return PageOut.of(edit_blocks(workspace, parse_page_id(page_id), body.version, body.command()))

    return router


def _structure_routes(repository: WorkspaceRepository) -> APIRouter:
    """Le rangement et les liens d'une page : sous-pages, déplacement, pages qui pointent ici, propriétés, titre."""
    router = APIRouter()
    open_page = OpenPage(repository)
    rename_page = RenamePage(repository)
    set_property = SetProperty(repository)
    move_page = MovePage(repository)
    remove_property = RemoveProperty(repository)
    create_child_page = CreateChildPage(repository)
    create_monthly_plan = CreateMonthlyPlan(repository)
    get_backlinks = GetBacklinks(repository)
    link_to_page = LinkToPage(repository)

    @router.post("/api/workspaces/{workspace}/children/{page_id:path}", status_code=201)
    def new_child_page(workspace: str, page_id: str, body: ChildPageIn) -> PageSummaryOut:
        child = create_child_page(workspace, parse_page_id(page_id), body.title, body.position, body.version)
        return PageSummaryOut.of(child)

    @router.post("/api/workspaces/{workspace}/monthly-plans/{page_id:path}", status_code=201)
    def new_monthly_plan(workspace: str, page_id: str, body: MonthlyPlanIn) -> PageSummaryOut:
        """La page d'un mois (« AAAA-MM. Task »), créée sous la page à un endroit de celle-ci."""
        plan = create_monthly_plan(workspace, parse_page_id(page_id), body.month, body.position, body.version)
        return PageSummaryOut.of(plan)

    @router.post("/api/workspaces/{workspace}/move/{page_id:path}")
    def move(workspace: str, page_id: str, body: MoveIn) -> PageSummaryOut:
        """Range la page sous une autre ; son bloc passe à la fin de la nouvelle page parente."""
        return PageSummaryOut.of(move_page(workspace, parse_page_id(page_id), parse_page_id(body.parent)))

    @router.get("/api/workspaces/{workspace}/backlinks/{page_id:path}")
    def backlinks(workspace: str, page_id: str) -> list[PageSummaryOut]:
        return [PageSummaryOut.of(s) for s in get_backlinks(workspace, parse_page_id(page_id))]

    @router.get("/api/workspaces/{workspace}/link/{page_id:path}")
    def link(workspace: str, page_id: str, target: str) -> LinkMarkdownOut:
        return LinkMarkdownOut(markdown=link_to_page(workspace, parse_page_id(page_id), parse_page_id(target)))

    @router.put("/api/workspaces/{workspace}/properties/{page_id:path}")
    def change_property(workspace: str, page_id: str, body: PropertyIn) -> PropertiesOut:
        """Ajoute ou change une propriété texte ; value à null la retire."""
        page = parse_page_id(page_id)
        if body.value is None:
            source = remove_property(workspace, page, body.name, body.version)
        else:
            source = set_property(workspace, page, body.name, body.value, body.version)
        properties = open_page(workspace, page).page.properties
        return PropertiesOut(properties=[PropertyOut.of(p) for p in properties], version=source.version)

    @router.put("/api/workspaces/{workspace}/title/{page_id:path}")
    def rename(workspace: str, page_id: str, body: TitleIn) -> TitleOut:
        source = rename_page(workspace, parse_page_id(page_id), body.title, body.version)
        return TitleOut(title=open_page(workspace, parse_page_id(page_id)).page.title, version=source.version)

    return router



def _imports_routes(pdf_import: ImportPdf | None, page_import: ImportPage | None) -> APIRouter:
    """Les pages créées depuis une adresse (PDF, page web)."""
    router = APIRouter()

    @router.post("/api/workspaces/{workspace}/imports/{page_id:path}", status_code=201)
    def import_pdf(workspace: str, page_id: str, body: ImportIn) -> PageSummaryOut:
        """Page « source, Raw, Transcript » créée depuis l'adresse d'un PDF, à un endroit de la page."""
        if pdf_import is None:
            raise HTTPException(status_code=503, detail="L'import de PDF n'est pas disponible.")
        child = pdf_import(workspace, parse_page_id(page_id), body.url, body.title, body.position, body.version)
        return PageSummaryOut.of(child)

    @router.post("/api/workspaces/{workspace}/web-imports/{page_id:path}", status_code=201)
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

    return router



def _live_routes(repository: WorkspaceRepository, hub: ChangeHub) -> APIRouter:
    """La mise à jour en direct : les pages qui changent, au fur et à mesure."""
    router = APIRouter()

    @router.get("/api/workspaces/{workspace}/events")
    def events(workspace: str, request: Request) -> StreamingResponse:
        """Les pages du workspace qui changent, au fur et à mesure (« server-sent events »)."""
        return StreamingResponse(
            page_events(hub, workspace, request),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return router


def page_routes(
    repository: WorkspaceRepository, hub: ChangeHub, pdf_import: ImportPdf | None, page_import: ImportPage | None
) -> APIRouter:
    router = APIRouter()
    for part in (
        _navigation_routes(repository),
        _reading_routes(repository),
        _structure_routes(repository),
        _imports_routes(pdf_import, page_import),
        _live_routes(repository, hub),
    ):
        router.include_router(part)
    return router

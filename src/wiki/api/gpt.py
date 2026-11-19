"""Routes pour un GPT de ChatGPT (« Actions ») : peu d'opérations, paramètres simples, descriptions
écrites pour une IA. Montées sous /api/gpt ; protégées comme le reste de l'API (clé d'API).
Une clé ne donne accès qu'à son workspace : le préciser est alors inutile.
Leur description OpenAPI (/api/gpt/openapi.json) est publique : ChatGPT l'importe par son adresse.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from wiki.api.errors import install_error_handlers, parse_page_id
from wiki.api.scope import check_workspace, key_workspace
from wiki.application.ports import LinkFix, WorkspaceRepository
from wiki.application.use_cases import (
    Written,
    AppendToPage,
    ChangePropertyNow,
    CreatePageAtEnd,
    ImportPageAtEnd,
    ImportPdfAtEnd,
    GetPageTree,
    ListWorkspaces,
    MovePage,
    OpenPage,
    PageReading,
    PageTree,
    ReadPage,
    ReplacePage,
    SearchEverywhere,
    SetTranscript,
)

DESCRIPTION = """Wiki de documentation organisé en workspaces. Chaque workspace a une page principale ;
les autres pages sont rangées les unes sous les autres. Une page est identifiée par son workspace
et son chemin (ex. workspace « doc », page « accueil/architecture »). Avec une clé d'API, seul le
workspace de la clé est accessible et il peut être omis dans les requêtes. Le contenu est du Markdown :
titres (# à #####), puces, listes numérotées, cases à cocher (- [ ]), citations, callouts Obsidian
(> [!note] Titre), blocs de code, séparateurs, gras, italique, barré, code, liens. Une page peut aussi
porter des propriétés texte (nom → valeur), comme dans Obsidian ; quand le contenu vient d'internet,
indiquer son adresse dans la propriété « source ».

Liens entre pages : le chemin d'une page dans l'API (« accueil/livre/texte ») n'est pas son lien Markdown.
Un lien s'écrit relativement au dossier de la page qui le contient, avec « .md » : depuis la page
« accueil/livre », la sous-page « accueil/livre/texte » s'écrit [Texte](livre/texte.md). Un lien écrit avec
le chemin complet est corrigé par le wiki (fixed_links dans la réponse) ; un lien vers une page qui n'existe
pas est signalé (broken_links) : le corriger."""

SECTION_FIELD = (
    "Titre de la page parente sous lequel ranger le lien de la nouvelle page (ex. « FR ») : à la fin de cette "
    "section. Facultatif : à la fin de la page parente par défaut. Refusé si le titre est absent ou en double."
)
WORKSPACE_FIELD = "Workspace ; facultatif : par défaut, celui de la clé d'API."
PROPERTIES_FIELD = (
    "Propriétés texte de la page (nom → valeur), facultatives. Quand le contenu vient d'internet, "
    'donner son adresse : {"source": "https://…"}.'
)

# Les écritures peuvent être « toujours autorisées » dans ChatGPT (sinon confirmation à chaque fois).
WRITE = {"x-openai-isConsequential": False}


class WorkspaceItem(BaseModel):
    workspace: str
    main_page: str = Field(description="Chemin de la page principale.")
    title: str = Field(description="Titre de la page principale.")


class SearchResult(BaseModel):
    workspace: str
    page: str = Field(description="Chemin de la page, à passer à readPage.")
    title: str
    snippet: str = Field(description="Extrait autour des mots trouvés.")


class TreeItem(BaseModel):
    page: str
    title: str
    depth: int = Field(description="0 pour la page principale, 1 pour ses enfants, etc.")


class Tree(BaseModel):
    workspace: str
    pages: list[TreeItem]


class ChildPage(BaseModel):
    page: str
    title: str


class FixedLink(BaseModel):
    written: str
    fixed: str


class PageContent(BaseModel):
    workspace: str
    page: str
    title: str
    version: str = Field(description="À renvoyer à replacePage pour remplacer le contenu.")
    markdown: str
    path: list[str] = Field(description="Titres de la page principale jusqu'à cette page.")
    children: list[ChildPage]
    properties: dict[str, str] = Field(description="Propriétés de la page (nom → valeur), par exemple sa source.")
    links_to_fix: list[FixedLink] = Field(
        [], description="Liens écrits avec le chemin de la page dans le workspace : ils ne mènent nulle part ; "
        "fixed est le bon lien. Les réécrire, par exemple avec replacePage (le wiki les corrige à l'écriture)."
    )
    broken_links: list[str] = Field([], description="Liens vers des pages qui n'existent pas.")
    unlinked_children: list[ChildPage] = Field(
        [], description="Sous-pages sans lien dans le contenu : le wiki les affiche en bas de la page. "
        "Ajouter leur lien à l'endroit voulu."
    )


class NewPage(BaseModel):
    workspace: str | None = Field(None, description=WORKSPACE_FIELD)
    parent: str = Field(description="Chemin de la page sous laquelle ranger la nouvelle page.")
    title: str
    markdown: str = Field("", description="Contenu Markdown de la page (facultatif).")
    properties: dict[str, str] = Field({}, description=PROPERTIES_FIELD)
    section: str | None = Field(None, description=SECTION_FIELD)


class PageRef(BaseModel):
    workspace: str
    page: str
    title: str


class Append(BaseModel):
    workspace: str | None = Field(None, description=WORKSPACE_FIELD)
    page: str
    markdown: str = Field(description="Markdown à ajouter à la fin de la page.")


class Replace(BaseModel):
    workspace: str | None = Field(None, description=WORKSPACE_FIELD)
    page: str
    markdown: str = Field(description="Nouveau contenu complet de la page (sans le titre).")
    version: str = Field(description="Version obtenue par readPage juste avant.")


class PdfImport(BaseModel):
    workspace: str | None = Field(None, description=WORKSPACE_FIELD)
    url: str = Field(description="Adresse (http ou https) du PDF.")
    title: str = Field(description="Titre de la page à créer.")
    parent: str | None = Field(None, description="Page sous laquelle ranger la nouvelle page ; par défaut la page principale.")


class PageImport(BaseModel):
    workspace: str | None = Field(None, description=WORKSPACE_FIELD)
    url: str = Field(description="Adresse (http ou https) de la page web ou du PDF.")
    title: str = Field(description="Titre de la page à créer.")
    parent: str | None = Field(None, description="Page sous laquelle ranger la nouvelle page ; par défaut la page principale.")


class ImportedPage(BaseModel):
    workspace: str
    page: str
    title: str
    content_imported: bool = Field(description="Le contenu a-t-il été récupéré par le wiki ?")
    reason: str | None = Field(description="Pourquoi il ne l'a pas été (alors, fournir son transcript avec setTranscript).")
    pending: bool = Field(description="PDF : la transcription arrive quelques instants plus tard.")


class TranscriptIn(BaseModel):
    workspace: str | None = Field(None, description=WORKSPACE_FIELD)
    page: str
    markdown: str = Field(description="Le texte de la page, en Markdown, le plus complet possible.")


class PageMove(BaseModel):
    workspace: str | None = Field(None, description=WORKSPACE_FIELD)
    page: str = Field(description="Chemin de la page à déplacer.")
    parent: str = Field(description="Chemin de la page sous laquelle la ranger.")


class PropertyChange(BaseModel):
    workspace: str | None = Field(None, description=WORKSPACE_FIELD)
    page: str
    name: str = Field(description="Nom de la propriété, par exemple « source ».")
    value: str | None = Field(description="Nouvelle valeur (texte sur une ligne) ; null pour retirer la propriété.")


class LinkReport(BaseModel):
    """Liens d'un Markdown écrit par l'IA, vérifiés par le wiki."""

    fixed_links: list[FixedLink] = Field(
        [], description="Liens écrits avec le chemin de la page dans le workspace, corrigés en lien relatif."
    )
    broken_links: list[str] = Field([], description="Liens vers des pages qui n'existent pas : à corriger.")

    @staticmethod
    def of(links: LinkFix) -> dict:
        return {
            "fixed_links": [FixedLink(written=w, fixed=f) for w, f in links.fixed],
            "broken_links": list(links.broken),
        }


class Saved(LinkReport):
    workspace: str
    page: str
    version: str
    removed_blocks: list[str] = Field(
        [], description="Début des blocs qui ont disparu de la page : vérifier que c'était voulu."
    )
    unlinked_children: list[ChildPage] = Field(
        [], description="Sous-pages qui étaient liées et ne le sont plus (affichées en bas de la page) : remettre "
        "leur lien si ce n'était pas voulu."
    )


def saved(workspace: str, page: str, written: Written) -> Saved:
    return Saved(
        workspace=workspace,
        page=page,
        version=written.version,
        removed_blocks=list(written.removed),
        unlinked_children=[ChildPage(page=str(c.id), title=c.title) for c in written.unlinked],
        **LinkReport.of(written.links),
    )


class Trashed(BaseModel):
    workspace: str
    page: str
    title: str
    pages: int = Field(description="Nombre de pages mises à la corbeille : la page et ses sous-pages.")
    trash_id: str = Field(description="À donner pour restaurer la page.")


class CreatedPage(PageRef, LinkReport):
    pass


def tree_out(workspace: str, root: PageTree) -> Tree:
    """L'arborescence mise à plat, dans l'ordre, avec la profondeur de chaque page (GPT et serveur MCP)."""

    def flatten(node: PageTree, depth: int) -> list[TreeItem]:
        item = TreeItem(page=str(node.page.id), title=node.page.title, depth=depth)
        return [item, *(i for child in node.children for i in flatten(child, depth + 1))]

    return Tree(workspace=workspace, pages=flatten(root, 0))


def page_content(workspace: str, page: str, reading: PageReading) -> PageContent:
    """Une page lue par une IA (GPT et serveur MCP)."""
    view, source = reading.view, reading.source
    return PageContent(
        workspace=workspace,
        page=page,
        title=view.page.title,
        version=source.version,
        markdown=source.markdown,
        path=[s.title for s in view.breadcrumb],
        children=[ChildPage(page=str(c.id), title=c.title) for c in view.children],
        properties={p.name: p.value for p in view.page.properties},
        links_to_fix=[FixedLink(written=w, fixed=f) for w, f in reading.links.fixed] if reading.links else [],
        broken_links=list(reading.links.broken) if reading.links else [],
        unlinked_children=[ChildPage(page=str(c.id), title=c.title) for c in view.unlinked_children],
    )


def create_gpt_app(
    repository: WorkspaceRepository,
    public_url: str | None,
    import_pdf: ImportPdfAtEnd | None = None,
    import_page: ImportPageAtEnd | None = None,
) -> FastAPI:
    app = FastAPI(
        title="Wiki",
        version="1.0",
        description=DESCRIPTION,
        servers=[{"url": f"{public_url.rstrip('/')}/api/gpt"}] if public_url else None,
        root_path_in_servers=False,  # seule l'adresse publique doit être annoncée à ChatGPT
        docs_url=None,
        redoc_url=None,
    )
    install_error_handlers(app)
    list_workspaces = ListWorkspaces(repository)
    open_page = OpenPage(repository)
    get_tree = GetPageTree(repository)
    search = SearchEverywhere(repository)
    read = ReadPage(repository)
    replace = ReplacePage(repository)
    create_at_end = CreatePageAtEnd(repository)
    change_property = ChangePropertyNow(repository)
    set_transcript = SetTranscript(repository)
    move_page = MovePage(repository)
    append = AppendToPage(repository)

    def target(request: Request, workspace: str | None) -> str:
        """Le workspace visé : celui de la clé d'API s'il n'est pas précisé."""
        if not workspace:
            workspace = key_workspace(request)
            if workspace is None:
                raise HTTPException(status_code=422, detail="Préciser le workspace.")
        check_workspace(request, workspace)
        return workspace

    @app.get(
        "/workspaces",
        operation_id="listWorkspaces",
        description="Liste les workspaces du wiki, avec leur page principale.",
    )
    def workspaces(request: Request) -> list[WorkspaceItem]:
        allowed = key_workspace(request)
        return [
            WorkspaceItem(
                workspace=w.name,
                main_page=str(w.main_page),
                title=open_page(w.name, w.main_page).page.title,
            )
            for w in list_workspaces()
            if allowed in (None, w.name)
        ]

    @app.get(
        "/search",
        operation_id="searchPages",
        description="Cherche des pages contenant tous les mots donnés (sans tenir compte des majuscules ni des "
        "accents), dans le workspace de la clé d'API (ou, sans clé, dans tous ou dans un seul). Meilleurs résultats d'abord.",
    )
    def search_pages(request: Request, q: str, workspace: str | None = None) -> list[SearchResult]:
        if workspace or key_workspace(request) is not None:
            workspace = target(request, workspace)
        return [
            SearchResult(workspace=name, page=str(m.page.id), title=m.page.title, snippet=m.snippet)
            for name, m in search(q, workspace)
        ]

    @app.get(
        "/tree",
        operation_id="getPageTree",
        description="Toutes les pages d'un workspace, dans l'ordre, avec leur profondeur dans le rangement.",
    )
    def tree(request: Request, workspace: str | None = None) -> Tree:
        workspace = target(request, workspace)
        return tree_out(workspace, get_tree(workspace))

    @app.get(
        "/page",
        operation_id="readPage",
        description="Lit une page : son titre, son contenu Markdown, son chemin depuis la page principale et "
        "ses pages enfants.",
    )
    def read_page(request: Request, page: str, workspace: str | None = None) -> PageContent:
        workspace = target(request, workspace)
        return page_content(workspace, page, read(workspace, parse_page_id(page)))

    @app.post(
        "/pages",
        status_code=201,
        operation_id="createPage",
        description="Crée une page sous une page existante (un lien vers elle est ajouté à la fin de la page "
        "parente, ou à la fin de la section donnée par section), avec éventuellement son contenu Markdown et ses propriétés (dont « source »). Refusé si une page voisine porte déjà ce titre. "
        "Pour une page faite d'une adresse (page web ou PDF), utiliser importPage à la place.",
        openapi_extra=WRITE,
    )
    def create_page(request: Request, body: NewPage) -> CreatedPage:
        workspace = target(request, body.workspace)
        created = create_at_end(
            workspace, parse_page_id(body.parent), body.title, body.markdown, body.properties, body.section
        )
        return CreatedPage(
            workspace=workspace, page=str(created.page.id), title=created.page.title, **LinkReport.of(created.links)
        )

    @app.post(
        "/append",
        operation_id="appendToPage",
        description="Ajoute du Markdown à la fin d'une page existante, sans toucher au reste.",
        openapi_extra=WRITE,
    )
    def append_to_page(request: Request, body: Append) -> Saved:
        workspace = target(request, body.workspace)
        written = append(workspace, parse_page_id(body.page), body.markdown)
        return Saved(workspace=workspace, page=body.page, version=written.version, **LinkReport.of(written.links))

    @app.put(
        "/page",
        operation_id="replacePage",
        description="Remplace tout le contenu d'une page. Lire la page d'abord (readPage) et renvoyer sa version : "
        "si la page a changé entre-temps, la modification est refusée (409) et il faut la relire.",
        openapi_extra=WRITE,
    )
    def replace_page(request: Request, body: Replace) -> Saved:
        workspace = target(request, body.workspace)
        written = replace(workspace, parse_page_id(body.page), body.markdown, body.version)
        return Saved(workspace=workspace, page=body.page, version=written.version, **LinkReport.of(written.links))

    @app.post(
        "/import-page",
        status_code=201,
        operation_id="importPage",
        description="Crée une page à partir d'une adresse : la source en propriété et le contenu principal de la page "
        "(sans menus ni publicités) sous « Transcript ». Une adresse de PDF est importée comme un PDF. Si le wiki ne peut "
        "pas récupérer le contenu (page en JavaScript, connexion requise, site qui refuse les robots…), la page est "
        "quand même créée : content_imported vaut false et reason dit pourquoi ; fournir alors son propre transcript "
        "avec setTranscript. Refusé si une page voisine porte déjà ce titre.",
        openapi_extra=WRITE,
    )
    def import_page_route(request: Request, body: PageImport) -> ImportedPage:
        if import_page is None:
            raise HTTPException(status_code=503, detail="L'import de pages n'est pas disponible.")
        workspace = target(request, body.workspace)
        parent = parse_page_id(body.parent) if body.parent else None
        result = import_page(workspace, body.url, body.title, parent)
        return ImportedPage(
            workspace=workspace, page=str(result.page.id), title=result.page.title,
            content_imported=result.content_imported, reason=result.reason, pending=result.pending,
        )

    @app.post(
        "/transcript",
        operation_id="setTranscript",
        description="Quand le wiki n'a pas pu récupérer le contenu d'une page importée : donne son texte, lu par "
        "l'IA. Il remplace la section « Transcript » de la page, qui est marquée comme transcrite par une IA.",
        openapi_extra=WRITE,
    )
    def set_transcript_route(request: Request, body: TranscriptIn) -> Saved:
        workspace = target(request, body.workspace)
        source = set_transcript(workspace, parse_page_id(body.page), body.markdown)
        return Saved(workspace=workspace, page=body.page, version=source.version)

    @app.post(
        "/import-pdf",
        status_code=201,
        operation_id="importPdf",
        description="Crée une page à partir de l'adresse d'un PDF : la source en propriété, le PDF joint sous "
        "« Raw », et sa transcription en Markdown sous « Transcript », ajoutée en arrière-plan quelques instants plus "
        "tard (relire la page pour l'obtenir). Seulement les PDF ; refusé si une page voisine porte déjà ce titre.",
        openapi_extra=WRITE,
    )
    def import_pdf_route(request: Request, body: PdfImport) -> PageRef:
        if import_pdf is None:
            raise HTTPException(status_code=503, detail="L'import de PDF n'est pas disponible.")
        workspace = target(request, body.workspace)
        parent = parse_page_id(body.parent) if body.parent else None
        child = import_pdf(workspace, body.url, body.title, parent)
        return PageRef(workspace=workspace, page=str(child.id), title=child.title)

    @app.post(
        "/move",
        operation_id="movePage",
        description="Range une page sous une autre page (avec ses sous-pages et ses pièces jointes) ; son lien passe de "
        "l'ancienne page parente à la fin de la nouvelle, et tous les liens du wiki qui la concernent sont corrigés. "
        "Refusé pour la page principale, sous elle-même ou une de ses sous-pages, ou si le nom est déjà pris.",
        openapi_extra=WRITE,
    )
    def move_page_route(request: Request, body: PageMove) -> PageRef:
        workspace = target(request, body.workspace)
        moved = move_page(workspace, parse_page_id(body.page), parse_page_id(body.parent))
        return PageRef(workspace=workspace, page=str(moved.id), title=moved.title)

    @app.post(
        "/property",
        operation_id="setPageProperty",
        description="Ajoute ou change une propriété texte d'une page (par exemple « source » : l'adresse d'où vient "
        "le contenu), ou la retire avec une valeur null. Le reste de la page ne change pas.",
        openapi_extra=WRITE,
    )
    def set_page_property(request: Request, body: PropertyChange) -> Saved:
        workspace = target(request, body.workspace)
        source = change_property(workspace, parse_page_id(body.page), body.name, body.value)
        return Saved(workspace=workspace, page=body.page, version=source.version)

    return app

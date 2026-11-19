"""Routes pour un GPT de ChatGPT (« Actions ») : peu d'opérations, paramètres simples, descriptions
écrites pour une IA. Montées sous /api/gpt ; protégées comme le reste de l'API (clé d'API).
Une clé ne donne accès qu'à son workspace : le préciser est alors inutile.
Leur description OpenAPI (/api/gpt/openapi.json) est publique : ChatGPT l'importe par son adresse.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from wiki.api.errors import install_error_handlers, parse_page_id
from wiki.api.ai_mindmaps import COLOR_FIELD, NODE_FIELD, AiMindMap, AiMindMaps, AiNodeChange
from wiki.domain.kanban import is_kanban
from wiki.domain.mindmap import is_mindmap
from wiki.api.scope import check_workspace, key_workspaces
from wiki.application.ports import LinkFix, PageNotFound, WorkspaceRepository
from wiki.domain.model import PageId
from wiki.application.use_cases import (
    Written,
    DeletePage,
    RenamePageNow,
    ReplaceSection,
    RestorePage,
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
    SearchPages,
    SetTranscript,
)

DESCRIPTION = """Wiki de documentation organisé en workspaces. Chaque workspace a une page principale ;
les autres pages sont rangées les unes sous les autres. Une page est identifiée par son workspace
et son chemin (ex. workspace « doc », page « accueil/architecture »). Les workspaces sont indépendants :
chaque requête précise le sien ; avec une clé d'API, seuls ses workspaces sont accessibles. Le contenu est du Markdown :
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
MINDMAP_FIELD = (
    "La page est une carte mentale : son contenu n'est qu'une liste à puces (une puce de premier niveau par idée "
    "racine, les sous-puces pour ses enfants ; la note d'une idée est une citation « > … » juste sous sa puce), "
    "sans titres, paragraphes ni tableaux ; elle n'a pas de sous-pages. La lire et la modifier plutôt avec readMindMap "
    "et les actions *MindMapNode, nœud par nœud."
)
KANBAN_FIELD = (
    "La page est un tableau Kanban, tout entier dans ce Markdown : « ## » une colonne, « ### » une carte (couleur "
    "facultative « <!-- couleur: rouge --> » au bout du titre), sa description juste dessous, « #### Checklist : nom » "
    "suivi de cases « - [ ] », « #### Commentaires » suivi de « - **auteur** · AAAA-MM-JJ HH:MM · texte ». Garder ce "
    "format en le modifiant ; un tableau n'a pas de sous-pages."
)
WORKSPACE_FIELD = "Workspace sur lequel porte l'opération (les workspaces sont indépendants)."
PROPERTIES_FIELD = (
    "Propriétés texte de la page (nom → valeur), facultatives. Quand le contenu vient d'internet, "
    'donner son adresse : {"source": "https://…"}.'
)

# Les écritures peuvent être « toujours autorisées » dans ChatGPT (sinon confirmation à chaque fois).
WRITE = {"x-openai-isConsequential": False}
CONFIRM = {"x-openai-isConsequential": True}  # ChatGPT demande confirmation à chaque fois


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
    has_children: bool = Field(description="Vrai si la page a des sous-pages : get_page_tree avec cette page les donne.")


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
    mindmap: bool = Field(False, description=MINDMAP_FIELD)
    kanban: bool = Field(False, description=KANBAN_FIELD)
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
    workspace: str = Field(description=WORKSPACE_FIELD)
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
    workspace: str = Field(description=WORKSPACE_FIELD)
    page: str
    markdown: str = Field(description="Markdown à ajouter à la fin de la page (ou de la section).")
    section: str | None = Field(None, description="Titre de la page sous lequel ajouter (à la fin de sa section), "
                                "ex. « FR » ; la fin de la page par défaut.")


class SectionReplace(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    page: str
    section: str = Field(description="Titre de la section, ex. « FR ».")
    markdown: str = Field(description="Nouveau contenu de la section, sans son titre ; vide : la section est vidée.")


class Rename(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    page: str
    title: str


class PageToTrash(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    page: str


class Restore(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    trash_id: str = Field(description="Donné par trashPage.")


class Replace(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    page: str
    markdown: str = Field(description="Nouveau contenu complet de la page (sans le titre).")
    version: str = Field(description="Version obtenue par readPage juste avant.")


class PdfImport(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    url: str = Field(description="Adresse (http ou https) du PDF.")
    title: str = Field(description="Titre de la page à créer.")
    parent: str | None = Field(None, description="Page sous laquelle ranger la nouvelle page ; par défaut la page principale.")


class PageImport(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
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
    workspace: str = Field(description=WORKSPACE_FIELD)
    page: str
    markdown: str = Field(description="Le texte de la page, en Markdown, le plus complet possible.")


class PageMove(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    page: str = Field(description="Chemin de la page à déplacer.")
    parent: str = Field(description="Chemin de la page sous laquelle la ranger.")


class PropertyChange(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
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


class MindMapRef(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    page: str = Field(description="Chemin de la carte mentale.")


class NewMindMap(BaseModel):
    workspace: str = Field(description=WORKSPACE_FIELD)
    parent: str = Field(description="Chemin de la page sous laquelle créer la carte.")
    title: str
    section: str | None = Field(None, description=SECTION_FIELD)


class NewMindMapNode(MindMapRef):
    text: str
    parent_node: str | None = Field(None, description="Chemin du nœud parent ; sans lui, une nouvelle racine.")
    note: str | None = Field(None, description="Note sous le titre, en Markdown.")
    color: str | None = Field(None, description=COLOR_FIELD)


class MindMapNodeChange(MindMapRef):
    node: str = Field(description=NODE_FIELD)
    text: str | None = None
    note: str | None = Field(None, description="Note sous le titre, en Markdown ; « » pour la retirer.")
    color: str | None = Field(None, description=COLOR_FIELD)


class MindMapNodeMove(MindMapRef):
    node: str = Field(description=NODE_FIELD)
    new_parent_node: str | None = Field(None, description="Chemin du nouveau parent ; sans lui, le nœud devient une racine.")


class MindMapNode(MindMapRef):
    node: str = Field(description=NODE_FIELD)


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


def branch_out(workspace: str, page: PageId | None, get_tree: GetPageTree) -> Tree:
    """Une page (la page principale par défaut) suivie de ses sous-pages directes, dans l'ordre (GPT et serveur MCP) :
    l'IA descend d'un niveau à la fois, quelle que soit la taille du wiki."""
    if page is None:
        page = get_tree(workspace, open=()).page.id  # la page principale
    node = get_tree(workspace, open=page.lineage)  # la page et ses parents dépliés : rien d'autre n'est lu
    while node.page.id != page:
        node = next((child for child in node.children if child.page.id in page.lineage), None)
        if node is None:
            raise PageNotFound(str(page))

    def item(tree: PageTree) -> TreeItem:
        return TreeItem(page=str(tree.page.id), title=tree.page.title, depth=len(tree.page.id.segments) - 1, has_children=tree.has_children)

    return Tree(workspace=workspace, pages=[item(node), *(item(child) for child in node.children)])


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
        mindmap=is_mindmap(view.page),
        kanban=is_kanban(view.page),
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
    search = SearchPages(repository)
    read = ReadPage(repository)
    replace = ReplacePage(repository)
    create_at_end = CreatePageAtEnd(repository)
    change_property = ChangePropertyNow(repository)
    set_transcript = SetTranscript(repository)
    move_page = MovePage(repository)
    mindmaps = AiMindMaps(repository)
    append = AppendToPage(repository)
    replace_in_section = ReplaceSection(repository)
    rename = RenamePageNow(repository)
    delete = DeletePage(repository)
    restore = RestorePage(repository)

    def target(request: Request, workspace: str) -> str:
        """Le workspace visé, s'il est accessible avec la clé d'API ; les workspaces sont indépendants."""
        check_workspace(request, workspace)
        return workspace

    @app.get(
        "/workspaces",
        operation_id="listWorkspaces",
        description="Liste les workspaces du wiki, avec leur page principale.",
    )
    def workspaces(request: Request) -> list[WorkspaceItem]:
        allowed = key_workspaces(request)
        return [
            WorkspaceItem(
                workspace=w.name,
                main_page=str(w.main_page),
                title=open_page(w.name, w.main_page).page.title,
            )
            for w in list_workspaces()
            if allowed is None or w.name in allowed
        ]

    @app.get(
        "/search",
        operation_id="searchPages",
        description="Cherche des pages contenant tous les mots donnés (sans tenir compte des majuscules ni des "
        "accents), dans le workspace donné. Meilleurs résultats d'abord.",
    )
    def search_pages(request: Request, q: str, workspace: str) -> list[SearchResult]:
        workspace = target(request, workspace)
        return [
            SearchResult(workspace=workspace, page=str(m.page.id), title=m.page.title, snippet=m.snippet)
            for m in search(workspace, q)
        ]

    @app.get(
        "/tree",
        operation_id="getPageTree",
        description="Une page (la page principale si page est omis) puis ses sous-pages directes, dans l'ordre ; "
        "has_children dit si une sous-page a elle-même des sous-pages : redemander avec page pour descendre.",
    )
    def tree(request: Request, workspace: str, page: str | None = None) -> Tree:
        workspace = target(request, workspace)
        return branch_out(workspace, parse_page_id(page) if page else None, get_tree)

    @app.get(
        "/page",
        operation_id="readPage",
        description="Lit une page : son titre, son contenu Markdown, son chemin depuis la page principale et "
        "ses pages enfants.",
    )
    def read_page(request: Request, page: str, workspace: str) -> PageContent:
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
        description="Ajoute du Markdown à la fin d'une page existante, ou à la fin d'une de ses sections (section), "
        "sans toucher au reste.",
        openapi_extra=WRITE,
    )
    def append_to_page(request: Request, body: Append) -> Saved:
        workspace = target(request, body.workspace)
        return saved(workspace, body.page, append(workspace, parse_page_id(body.page), body.markdown, body.section))

    @app.post(
        "/section",
        operation_id="replaceSection",
        description="Remplace le contenu d'une seule section d'une page (les blocs sous un titre, jusqu'au titre suivant "
        "de même niveau ou de niveau supérieur) ; le titre et le reste de la page ne changent pas. À préférer à "
        "replacePage pour modifier une partie de page. Refusé si le titre est absent ou en double.",
        openapi_extra=WRITE,
    )
    def replace_section(request: Request, body: SectionReplace) -> Saved:
        workspace = target(request, body.workspace)
        return saved(workspace, body.page, replace_in_section(workspace, parse_page_id(body.page), body.section, body.markdown))

    @app.post(
        "/rename",
        operation_id="renamePage",
        description="Change le titre d'une page ; elle garde sa place et son chemin, ses liens restent valables.",
        openapi_extra=WRITE,
    )
    def rename_page(request: Request, body: Rename) -> PageRef:
        workspace = target(request, body.workspace)
        rename(workspace, parse_page_id(body.page), body.title)
        return PageRef(workspace=workspace, page=body.page, title=read(workspace, parse_page_id(body.page)).view.page.title)

    @app.post(
        "/trash",
        operation_id="trashPage",
        description="Met une page à la corbeille, avec ses sous-pages et ses pièces jointes ; restaurable avec "
        "restorePage (trash_id de la réponse). Seulement sur demande explicite. Refusé pour la page principale.",
        openapi_extra=CONFIRM,
    )
    def trash_page(request: Request, body: PageToTrash) -> Trashed:
        workspace = target(request, body.workspace)
        entry = delete(workspace, parse_page_id(body.page))
        return Trashed(workspace=workspace, page=body.page, title=entry.title, pages=entry.pages, trash_id=entry.id)

    @app.post(
        "/restore",
        operation_id="restorePage",
        description="Restaure une page mise à la corbeille (trash_id donné par trashPage), avec ses sous-pages : à sa "
        "place, ou sous la page principale si sa page parente n'existe plus.",
        openapi_extra=WRITE,
    )
    def restore_page(request: Request, body: Restore) -> PageRef:
        workspace = target(request, body.workspace)
        page_id = restore(workspace, body.trash_id)
        return PageRef(workspace=workspace, page=str(page_id), title=read(workspace, page_id).view.page.title)

    @app.put(
        "/page",
        operation_id="replacePage",
        description="Remplace tout le contenu d'une page. Lire la page d'abord (readPage) et renvoyer sa version : "
        "si la page a changé entre-temps, la modification est refusée (409) et il faut la relire.",
        openapi_extra=WRITE,
    )
    def replace_page(request: Request, body: Replace) -> Saved:
        workspace = target(request, body.workspace)
        return saved(workspace, body.page, replace(workspace, parse_page_id(body.page), body.markdown, body.version))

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

    # --- Cartes mentales : nœud par nœud, sans réécrire la carte ---

    @app.get("/mindmap", operation_id="readMindMap", response_model_exclude_none=True,
             description="Lit une carte mentale (page dont readPage dit mindmap à true) : ses nœuds en arbre, chacun avec "
             "son chemin (node : « 0 » la première racine, « 0.1 » son deuxième enfant), son texte, sa note et sa couleur.")
    def read_mindmap(request: Request, workspace: str, page: str) -> AiMindMap:
        return mindmaps.read(target(request, workspace), parse_page_id(page))

    @app.post("/mindmaps", status_code=201, operation_id="createMindMap", openapi_extra=WRITE,
              description="Crée une carte mentale vide sous une page (son lien à la fin de la page parente, ou de la "
              "section donnée). Puis y ajouter des nœuds avec addMindMapNode.")
    def create_mindmap(request: Request, body: NewMindMap) -> PageRef:
        workspace = target(request, body.workspace)
        summary = mindmaps.create(workspace, parse_page_id(body.parent), body.title, body.section)
        return PageRef(workspace=workspace, page=str(summary.id), title=summary.title)

    @app.post("/mindmap/nodes", operation_id="addMindMapNode", openapi_extra=WRITE, response_model_exclude_none=True,
              description="Ajoute un nœud à une carte mentale : à la fin des enfants de parent_node, ou une nouvelle "
              "racine. Rend la carte et le chemin du nouveau nœud.")
    def add_mindmap_node(request: Request, body: NewMindMapNode) -> AiNodeChange:
        workspace = target(request, body.workspace)
        return mindmaps.add(workspace, parse_page_id(body.page), body.text, body.parent_node, body.note, body.color)

    @app.post("/mindmap/node", operation_id="updateMindMapNode", openapi_extra=WRITE, response_model_exclude_none=True,
              description="Change le texte, la note ou la couleur d'un nœud (seulement ce qui est donné).")
    def update_mindmap_node(request: Request, body: MindMapNodeChange) -> AiNodeChange:
        workspace = target(request, body.workspace)
        return mindmaps.update(workspace, parse_page_id(body.page), body.node, body.text, body.note, body.color)

    @app.post("/mindmap/node/move", operation_id="moveMindMapNode", openapi_extra=WRITE, response_model_exclude_none=True,
              description="Déplace un nœud avec sa branche : sous new_parent_node, ou en racine. Les chemins peuvent "
              "changer : utiliser ceux de la réponse.")
    def move_mindmap_node(request: Request, body: MindMapNodeMove) -> AiNodeChange:
        workspace = target(request, body.workspace)
        return mindmaps.move(workspace, parse_page_id(body.page), body.node, body.new_parent_node)

    @app.post("/mindmap/node/delete", operation_id="deleteMindMapNode", openapi_extra=WRITE, response_model_exclude_none=True,
              description="Supprime un nœud avec sa branche. Seulement sur demande.")
    def delete_mindmap_node(request: Request, body: MindMapNode) -> AiNodeChange:
        workspace = target(request, body.workspace)
        return mindmaps.delete(workspace, parse_page_id(body.page), body.node)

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

"""Routes pour un GPT de ChatGPT (« Actions ») : peu d'opérations, paramètres simples, descriptions
écrites pour une IA. Montées sous /api/gpt ; protégées comme le reste de l'API (clé d'API).
Leur description OpenAPI (/api/gpt/openapi.json) est publique : ChatGPT l'importe par son adresse.
"""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from wiki.api.errors import install_error_handlers, parse_page_id
from wiki.application.ports import WorkspaceRepository
from wiki.application.use_cases import (
    AppendToPage,
    CreateChildPage,
    GetPageSource,
    GetPageTree,
    ListWorkspaces,
    OpenPage,
    PageTree,
    SavePageSource,
    SearchEverywhere,
)

DESCRIPTION = """Wiki de documentation organisé en workspaces. Chaque workspace a une page principale ;
les autres pages sont rangées les unes sous les autres. Une page est identifiée par son workspace
et son chemin (ex. workspace « doc », page « accueil/architecture »). Le contenu est du Markdown :
titres (# à #####), puces, listes numérotées, cases à cocher (- [ ]), citations, callouts Obsidian
(> [!note] Titre), blocs de code, séparateurs, gras, italique, barré, code, liens."""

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


class PageContent(BaseModel):
    workspace: str
    page: str
    title: str
    version: str = Field(description="À renvoyer à replacePage pour remplacer le contenu.")
    markdown: str
    path: list[str] = Field(description="Titres de la page principale jusqu'à cette page.")
    children: list[ChildPage]


class NewPage(BaseModel):
    workspace: str
    parent: str = Field(description="Chemin de la page sous laquelle ranger la nouvelle page.")
    title: str
    markdown: str = Field("", description="Contenu Markdown de la page (facultatif).")


class PageRef(BaseModel):
    workspace: str
    page: str
    title: str


class Append(BaseModel):
    workspace: str
    page: str
    markdown: str = Field(description="Markdown à ajouter à la fin de la page.")


class Replace(BaseModel):
    workspace: str
    page: str
    markdown: str = Field(description="Nouveau contenu complet de la page (sans le titre).")
    version: str = Field(description="Version obtenue par readPage juste avant.")


class Saved(BaseModel):
    workspace: str
    page: str
    version: str


def create_gpt_app(repository: WorkspaceRepository, public_url: str | None) -> FastAPI:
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
    get_source = GetPageSource(repository)
    save_source = SavePageSource(repository)
    create_child = CreateChildPage(repository)
    append = AppendToPage(repository)

    @app.get(
        "/workspaces",
        operation_id="listWorkspaces",
        description="Liste les workspaces du wiki, avec leur page principale.",
    )
    def workspaces() -> list[WorkspaceItem]:
        return [
            WorkspaceItem(
                workspace=w.name,
                main_page=str(w.main_page),
                title=open_page(w.name, w.main_page).page.title,
            )
            for w in list_workspaces()
        ]

    @app.get(
        "/search",
        operation_id="searchPages",
        description="Cherche des pages contenant tous les mots donnés (sans tenir compte des majuscules ni des "
        "accents), dans tous les workspaces ou dans un seul. Meilleurs résultats d'abord.",
    )
    def search_pages(q: str, workspace: str | None = None) -> list[SearchResult]:
        return [
            SearchResult(workspace=name, page=str(m.page.id), title=m.page.title, snippet=m.snippet)
            for name, m in search(q, workspace)
        ]

    @app.get(
        "/tree",
        operation_id="getPageTree",
        description="Toutes les pages d'un workspace, dans l'ordre, avec leur profondeur dans le rangement.",
    )
    def tree(workspace: str) -> Tree:
        def flatten(node: PageTree, depth: int) -> list[TreeItem]:
            item = TreeItem(page=str(node.page.id), title=node.page.title, depth=depth)
            return [item, *(i for child in node.children for i in flatten(child, depth + 1))]

        return Tree(workspace=workspace, pages=flatten(get_tree(workspace), 0))

    @app.get(
        "/page",
        operation_id="readPage",
        description="Lit une page : son titre, son contenu Markdown, son chemin depuis la page principale et "
        "ses pages enfants.",
    )
    def read_page(workspace: str, page: str) -> PageContent:
        page_id = parse_page_id(page)
        view = open_page(workspace, page_id)
        source = get_source(workspace, page_id)
        return PageContent(
            workspace=workspace,
            page=page,
            title=view.page.title,
            version=source.version,
            markdown=source.markdown,
            path=[s.title for s in view.breadcrumb],
            children=[ChildPage(page=str(c.id), title=c.title) for c in view.children],
        )

    @app.post(
        "/pages",
        status_code=201,
        operation_id="createPage",
        description="Crée une page sous une page existante (un lien vers elle est ajouté à la fin de la page "
        "parente), avec éventuellement son contenu Markdown. Refusé si une page voisine porte déjà ce titre.",
        openapi_extra=WRITE,
    )
    def create_page(body: NewPage) -> PageRef:
        parent_id = parse_page_id(body.parent)
        parent = open_page(body.workspace, parent_id).page
        child = create_child(body.workspace, parent_id, body.title, len(parent.block_sources), parent.version)
        if body.markdown.strip():
            version = get_source(body.workspace, child.id).version
            save_source(body.workspace, child.id, body.markdown, version)
        return PageRef(workspace=body.workspace, page=str(child.id), title=child.title)

    @app.post(
        "/append",
        operation_id="appendToPage",
        description="Ajoute du Markdown à la fin d'une page existante, sans toucher au reste.",
        openapi_extra=WRITE,
    )
    def append_to_page(body: Append) -> Saved:
        view = append(body.workspace, parse_page_id(body.page), body.markdown)
        return Saved(workspace=body.workspace, page=body.page, version=view.page.version)

    @app.put(
        "/page",
        operation_id="replacePage",
        description="Remplace tout le contenu d'une page. Lire la page d'abord (readPage) et renvoyer sa version : "
        "si la page a changé entre-temps, la modification est refusée (409) et il faut la relire.",
        openapi_extra=WRITE,
    )
    def replace_page(body: Replace) -> Saved:
        source = save_source(body.workspace, parse_page_id(body.page), body.markdown, body.version)
        return Saved(workspace=body.workspace, page=body.page, version=source.version)

    return app

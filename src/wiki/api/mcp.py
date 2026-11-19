"""Serveur MCP, pour brancher le wiki sur une IA (plugin ChatGPT, Claude…) : les mêmes opérations que
les routes du GPT (/api/gpt), sous forme d'outils MCP.

Servi en « Streamable HTTP » à /api/mcp, protégé comme le reste de l'API. La clé d'API se donne par
« Authorization: Bearer <clé> », ou, pour une IA qui ne sait pas envoyer d'en-tête, dans l'adresse :
/api/mcp/<clé>. Une clé ne donne accès qu'à son workspace.
"""

from __future__ import annotations

from collections.abc import Callable

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.requests import Request
from starlette.routing import BaseRoute

from wiki.api.errors import error_message
from wiki.api.gpt import (
    DESCRIPTION,
    ChildPage,
    PageContent,
    PageRef,
    Saved,
    SearchResult,
    Tree,
    TreeItem,
)
from wiki.api.scope import check_workspace
from wiki.application.ports import WorkspaceNotFound, WorkspaceRepository
from wiki.application.use_cases import (
    AppendToPage,
    CreateChildPage,
    GetPageSource,
    GetPageTree,
    OpenPage,
    PageTree,
    SavePageSource,
    SearchEverywhere,
)
from wiki.domain.model import InvalidPageId, PageId

MCP_PATH = "/api/mcp"

READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
OVERWRITE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False)

INSTRUCTIONS = (
    DESCRIPTION
    + """

Avant de répondre sur le contenu du wiki : chercher (search_pages) puis lire les pages utiles (read_page),
et citer les pages utilisées. Pour écrire : créer une page (create_page) sous la page la plus pertinente,
ou compléter une page (append_to_page) ; ne remplacer une page entière (replace_page) que sur demande,
après l'avoir relue."""
)

def create_mcp(repository: WorkspaceRepository) -> tuple[list[BaseRoute], StreamableHTTPSessionManager]:
    """Les routes du serveur MCP, et le gestionnaire de sessions à faire tourner pendant la vie de l'application."""
    server = MCPServer(name="Wiki", instructions=INSTRUCTIONS)
    open_page = OpenPage(repository)
    get_tree = GetPageTree(repository)
    search = SearchEverywhere(repository)
    get_source = GetPageSource(repository)
    save_source = SavePageSource(repository)
    create_child = CreateChildPage(repository)
    append = AppendToPage(repository)

    @server.tool(description="Cherche les pages contenant tous les mots donnés (sans tenir compte des majuscules "
                 "ni des accents). Meilleurs résultats d'abord, avec un extrait.", annotations=READ)
    def search_pages(query: str, ctx: Context, workspace: str | None = None) -> list[SearchResult]:
        name = target(ctx, workspace)
        return run(lambda: [
            SearchResult(workspace=w, page=str(m.page.id), title=m.page.title, snippet=m.snippet)
            for w, m in search(query, name)
        ])

    @server.tool(description="Toutes les pages du workspace, dans l'ordre, avec leur profondeur dans le rangement.",
                 annotations=READ)
    def get_page_tree(ctx: Context, workspace: str | None = None) -> Tree:
        name = target(ctx, workspace)

        def flatten(node: PageTree, depth: int) -> list[TreeItem]:
            item = TreeItem(page=str(node.page.id), title=node.page.title, depth=depth)
            return [item, *(i for child in node.children for i in flatten(child, depth + 1))]

        return run(lambda: Tree(workspace=name, pages=flatten(get_tree(name), 0)))

    @server.tool(description="Lit une page (chemin donné par search_pages ou get_page_tree) : titre, contenu "
                 "Markdown, version, chemin depuis la page principale, pages enfants.", annotations=READ)
    def read_page(page: str, ctx: Context, workspace: str | None = None) -> PageContent:
        name = target(ctx, workspace)

        def read() -> PageContent:
            page_id = parse(page)
            view = open_page(name, page_id)
            source = get_source(name, page_id)
            return PageContent(
                workspace=name,
                page=page,
                title=view.page.title,
                version=source.version,
                markdown=source.markdown,
                path=[s.title for s in view.breadcrumb],
                children=[ChildPage(page=str(c.id), title=c.title) for c in view.children],
            )

        return run(read)

    @server.tool(description="Crée une page sous une page existante (un lien vers elle est ajouté à la fin de la "
                 "page parente), avec éventuellement son contenu Markdown. Refusé si une page voisine porte déjà "
                 "ce titre.", annotations=WRITE)
    def create_page(parent: str, title: str, ctx: Context, markdown: str = "", workspace: str | None = None) -> PageRef:
        name = target(ctx, workspace)

        def create() -> PageRef:
            parent_id = parse(parent)
            parent_page = open_page(name, parent_id).page
            child = create_child(name, parent_id, title, len(parent_page.block_sources), parent_page.version)
            if markdown.strip():
                save_source(name, child.id, markdown, get_source(name, child.id).version)
            return PageRef(workspace=name, page=str(child.id), title=child.title)

        return run(create)

    @server.tool(description="Ajoute du Markdown à la fin d'une page existante, sans toucher au reste.",
                 annotations=WRITE)
    def append_to_page(page: str, markdown: str, ctx: Context, workspace: str | None = None) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: Saved(workspace=name, page=page, version=append(name, parse(page), markdown).page.version))

    @server.tool(description="Remplace tout le contenu d'une page (sans le titre). Lire la page d'abord (read_page) "
                 "et donner sa version : si la page a changé entre-temps, c'est refusé et il faut la relire.",
                 annotations=OVERWRITE)
    def replace_page(page: str, markdown: str, version: str, ctx: Context, workspace: str | None = None) -> Saved:
        name = target(ctx, workspace)
        return run(lambda: Saved(
            workspace=name, page=page, version=save_source(name, parse(page), markdown, version).version
        ))

    app = server.streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        # Le Host vaut l'adresse publique (tunnel) : l'accès est protégé par la clé d'API, pas par le Host.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    handler = app.routes[0]
    key_in_path = type(handler)(f"{MCP_PATH}/{{key}}", endpoint=handler.endpoint)  # type: ignore[attr-defined]
    return [handler, key_in_path], server.session_manager


def target(ctx: Context, workspace: str | None) -> str:
    """Le workspace visé : celui de la clé d'API s'il n'est pas précisé."""
    request: Request = ctx.request_context.request  # type: ignore[assignment]
    allowed: str | None = getattr(request.state, "workspace", None)
    if not workspace:
        if allowed is None:
            raise ToolError("Préciser le workspace.")
        workspace = allowed
    try:
        check_workspace(request, workspace)
    except WorkspaceNotFound as error:
        raise ToolError(error_message(error) or str(error)) from None
    return workspace


def parse(raw: str) -> PageId:
    try:
        return PageId.parse(raw)
    except InvalidPageId:
        raise ToolError(f"introuvable : {raw}") from None


def run[T](action: Callable[[], T]) -> T:
    """Exécute l'action ; une erreur métier devient un message lisible pour l'IA."""
    try:
        return action()
    except ToolError:
        raise
    except Exception as error:
        message = error_message(error)
        if message is None:
            raise
        raise ToolError(message) from None

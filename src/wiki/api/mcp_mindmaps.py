"""Les outils MCP des cartes mentales : nœud par nœud, sans réécrire la carte."""

from __future__ import annotations

from mcp.server.mcpserver import Context, MCPServer

from wiki.api.ai_models import (
    PageRef,
)
from wiki.api.ai_mindmaps import COLOR_FIELD, AiMindMap, AiMindMaps, AiNodeChange
from wiki.application.ports import WorkspaceRepository
from wiki.api.mcp_common import OVERWRITE, READ, WRITE, parse, run, target


def register_mindmap_tools(server: MCPServer, repository: WorkspaceRepository) -> None:
    """Lire une carte mentale, la créer, et modifier ses nœuds."""
    mindmaps = AiMindMaps(repository)

    @server.tool(description="Lit une carte mentale (page dont read_page dit mindmap à true) : ses nœuds en arbre, "
                 "chacun avec son chemin (node : « 0 » la première racine, « 0.1 » son deuxième enfant), son texte, "
                 "sa note et sa couleur. Les chemins servent aux outils *_mindmap_node.", annotations=READ)
    def read_mindmap(workspace: str, page: str, ctx: Context) -> AiMindMap:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.read(name, parse(page)))

    @server.tool(description="Crée une carte mentale vide sous une page (son lien est ajouté à la fin de la page "
                 "parente, ou à la fin de la section « section »). Puis y ajouter des nœuds avec add_mindmap_node.",
                 annotations=WRITE)
    def create_mindmap(workspace: str, parent: str, title: str, ctx: Context, section: str | None = None) -> PageRef:
        name = target(ctx, workspace)

        def create() -> PageRef:
            summary = mindmaps.create(name, parse(parent), title, section)
            return PageRef(workspace=name, page=str(summary.id), title=summary.title)

        return run(create)

    @server.tool(description="Ajoute un nœud à une carte mentale : à la fin des enfants de parent_node, ou une "
                 f"nouvelle racine sans parent_node. Note (Markdown) et couleur ({COLOR_FIELD}) facultatives. Rend la carte "
                 "et le chemin du nouveau nœud (node).", annotations=WRITE)
    def add_mindmap_node(
        workspace: str, page: str, text: str, ctx: Context,
        parent_node: str | None = None, note: str | None = None, color: str | None = None,
    ) -> AiNodeChange:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.add(name, parse(page), text, parent_node, note, color))

    @server.tool(description="Change le texte, la note ou la couleur d'un nœud d'une carte mentale (seulement ce qui "
                 "est donné ; « » retire la note ou la couleur). Le reste de la carte ne change pas.", annotations=WRITE)
    def update_mindmap_node(
        workspace: str, page: str, node: str, ctx: Context,
        text: str | None = None, note: str | None = None, color: str | None = None,
    ) -> AiNodeChange:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.update(name, parse(page), node, text, note, color))

    @server.tool(description="Déplace un nœud d'une carte mentale, avec sa branche : à la fin des enfants de "
                 "new_parent_node, ou en racine sans new_parent_node. Refusé dans sa propre branche. Les chemins des "
                 "nœuds peuvent changer : utiliser ceux de la réponse.", annotations=WRITE)
    def move_mindmap_node(
        workspace: str, page: str, node: str, ctx: Context, new_parent_node: str | None = None
    ) -> AiNodeChange:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.move(name, parse(page), node, new_parent_node))

    @server.tool(description="Supprime un nœud d'une carte mentale, avec sa branche. Seulement sur demande. Les chemins "
                 "des nœuds suivants changent : utiliser ceux de la réponse.", annotations=OVERWRITE)
    def delete_mindmap_node(workspace: str, page: str, node: str, ctx: Context) -> AiNodeChange:
        name = target(ctx, workspace)
        return run(lambda: mindmaps.delete(name, parse(page), node))

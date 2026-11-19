"""Cartes mentales pour une IA (serveur MCP et API du GPT) : la carte en arbre, chaque nœud désigné par son chemin
(« 0 » la première racine, « 0.1 » son deuxième enfant…), et les opérations nœud par nœud."""

from __future__ import annotations

from pydantic import BaseModel, Field

from wiki.application.mindmaps import ChangeMindMap, MindMapView, OpenMindMap
from wiki.application.ports import WorkspaceRepository
from wiki.application.use_cases import CreatePageAtEnd
from wiki.domain.mindmap import (
    MINDMAP_COLORS,
    MINDMAP_TYPE,
    TYPE_PROPERTY,
    Node,
    Path,
    add_node,
    delete_node,
    move_node,
    parse_node_path,
    update_node,
)
from wiki.domain.model import PageId, PageSummary

NODE_FIELD = "Chemin du nœud, donné par readMindMap / read_mindmap : « 0 » la première racine, « 0.1 » son deuxième enfant."
COLOR_FIELD = f"Couleur : {', '.join(MINDMAP_COLORS)} ; « » pour la retirer."


class AiNode(BaseModel):
    node: str = Field(description=NODE_FIELD)
    text: str
    note: str | None = Field(None, description="Note sous le titre, en Markdown.")
    color: str | None = None
    children: list[AiNode] = []


class AiMindMap(BaseModel):
    workspace: str
    page: str
    title: str
    version: str
    nodes: list[AiNode] = Field(description="Les racines de la carte, chacune avec ses enfants.")


class AiNodeChange(AiMindMap):
    node: str | None = Field(None, description="Chemin du nœud ajouté ou modifié, après l'opération.")


def ai_mindmap(workspace: str, view: MindMapView) -> AiMindMap:
    return AiMindMap(**_fields(workspace, view))


def _fields(workspace: str, view: MindMapView) -> dict:
    def node(n: Node, path: Path) -> AiNode:
        return AiNode(
            node=_written(path), text=n.text, note=n.note or None, color=n.color or None,
            children=[node(child, (*path, i)) for i, child in enumerate(n.children)],
        )

    return {
        "workspace": workspace, "page": str(view.page.id), "title": view.page.title, "version": view.version,
        "nodes": [node(root.node, (i,)) for i, root in enumerate(view.mindmap.roots)],
    }


def _written(path: Path) -> str:
    return ".".join(map(str, path))


class AiMindMaps:
    """Les opérations, partagées par le serveur MCP et l'API du GPT."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._open = OpenMindMap(repository)
        self._change = ChangeMindMap(repository)
        self._create = CreatePageAtEnd(repository)

    def read(self, workspace: str, page: PageId) -> AiMindMap:
        return ai_mindmap(workspace, self._open(workspace, page))

    def create(self, workspace: str, parent: PageId, title: str, section: str | None = None) -> PageSummary:
        return self._create(workspace, parent, title, "", {TYPE_PROPERTY: MINDMAP_TYPE}, section).page

    def add(self, workspace: str, page: PageId, text: str, parent_node: str | None, note: str | None, color: str | None) -> AiNodeChange:
        parent = parse_node_path(parent_node) if parent_node else None
        return self._apply(workspace, page, lambda m: add_node(m, parent, text, note or "", color or ""))

    def update(self, workspace: str, page: PageId, node: str, text: str | None, note: str | None, color: str | None) -> AiNodeChange:
        path = parse_node_path(node)
        return self._apply(workspace, page, lambda m: (update_node(m, path, text, note, color), path))

    def move(self, workspace: str, page: PageId, node: str, new_parent_node: str | None) -> AiNodeChange:
        path = parse_node_path(node)
        parent = parse_node_path(new_parent_node) if new_parent_node else None

        return self._apply(workspace, page, lambda m: move_node(m, path, parent))

    def delete(self, workspace: str, page: PageId, node: str) -> AiNodeChange:
        path = parse_node_path(node)
        return self._apply(workspace, page, lambda m: (delete_node(m, path), None))

    def _apply(self, workspace: str, page: PageId, change) -> AiNodeChange:
        view, path = self._change(workspace, page, change)
        return AiNodeChange(**_fields(workspace, view), node=_written(path) if path else None)


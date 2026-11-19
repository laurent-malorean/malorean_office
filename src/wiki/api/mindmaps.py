"""Routes des cartes mentales (un type de page du wiki) : créer une carte sous une page, l'ouvrir, l'enregistrer."""

from __future__ import annotations

from collections.abc import Mapping

from fastapi import APIRouter
from pydantic import BaseModel

from wiki.api.errors import parse_page_id
from wiki.api.schemas import BlockOut, ChildPageIn, PageSummaryOut, block_out
from wiki.application.mindmaps import CreateMindMap, MindMapView, OpenMindMap, SaveMindMap
from wiki.application.ports import WorkspaceRepository
from wiki.domain.mindmap import MindMap, Node, Root
from wiki.domain.model import Block


Notes = Mapping[tuple[int, ...], tuple[Block, ...]]


class NodeIO(BaseModel):
    text: str
    children: list[NodeIO] = []
    note: str | None = None  # Markdown sous le titre
    note_blocks: list[BlockOut] | None = None  # la note mise en forme, pour l'affichage (en lecture seule)
    color: str | None = None  # une couleur des canevas Obsidian : rouge, orange, jaune, vert, cyan, violet

    @classmethod
    def of(cls, node: Node, path: tuple[int, ...], notes: Notes) -> NodeIO:
        return cls(**_fields(node, path, notes))

    def node(self) -> Node:
        return Node(self.text, tuple(c.node() for c in self.children), self.note or "", self.color or "")


class RootIO(NodeIO):
    x: float
    y: float

    @classmethod
    def of_root(cls, root: Root, index: int, notes: Notes) -> RootIO:
        return cls(x=root.x, y=root.y, **_fields(root.node, (index,), notes))


def _fields(node: Node, path: tuple[int, ...], notes: Notes) -> dict:
    fields: dict = {"text": node.text, "children": [NodeIO.of(c, (*path, i), notes) for i, c in enumerate(node.children)]}
    if node.note:
        fields |= {"note": node.note, "note_blocks": [block_out(b) for b in notes.get(path, ())]}
    if node.color:
        fields["color"] = node.color
    return fields


class MindMapOut(BaseModel):
    id: str
    title: str
    version: str
    roots: list[RootIO]

    @classmethod
    def of(cls, view: MindMapView) -> MindMapOut:
        return cls(id=str(view.page.id), title=view.page.title, version=view.version,
                   roots=[RootIO.of_root(r, i, view.notes) for i, r in enumerate(view.mindmap.roots)])


class MindMapIn(BaseModel):
    version: str
    roots: list[RootIO]

    def mindmap(self) -> MindMap:
        return MindMap(tuple(Root(r.node(), r.x, r.y) for r in self.roots))


class SavedOut(BaseModel):
    version: str


def mindmap_routes(repository: WorkspaceRepository) -> APIRouter:
    router = APIRouter()
    create = CreateMindMap(repository)
    open_mindmap = OpenMindMap(repository)
    save = SaveMindMap(repository)

    @router.post("/api/workspaces/{workspace}/mindmaps/{page_id:path}", status_code=201)
    def new_mindmap(workspace: str, page_id: str, body: ChildPageIn) -> PageSummaryOut:
        """Une carte créée sous la page, à un endroit de celle-ci (son lien y apparaît)."""
        return PageSummaryOut.of(create(workspace, parse_page_id(page_id), body.title, body.position, body.version))

    @router.get("/api/workspaces/{workspace}/mindmap/{page_id:path}", response_model_exclude_none=True)
    def get_mindmap(workspace: str, page_id: str) -> MindMapOut:
        return MindMapOut.of(open_mindmap(workspace, parse_page_id(page_id)))

    @router.put("/api/workspaces/{workspace}/mindmap/{page_id:path}")
    def put_mindmap(workspace: str, page_id: str, body: MindMapIn) -> SavedOut:
        return SavedOut(version=save(workspace, parse_page_id(page_id), body.mindmap(), body.version))

    return router

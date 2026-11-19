"""Cartes mentales : un type de page du wiki (voir domain/mindmap.py). Une carte se crée sous une page, comme une
sous-page ; elle s'ouvre et s'enregistre entière."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field

from wiki.application.ports import WorkspaceRepository
from wiki.application.use_cases import CreateChildPage
from wiki.domain.mindmap import MINDMAP_TYPE, TYPE_PROPERTY, MindMap, Node, NotAMindMap, Path, is_mindmap
from wiki.domain.model import Block, Page, PageId, PageSummary, page_links


@dataclass(frozen=True)
class MindMapView:
    page: PageSummary
    version: str
    mindmap: MindMap
    # La note de chaque nœud qui en a une, en blocs, par chemin du nœud (racine, enfant, petit-enfant…).
    notes: Mapping[tuple[int, ...], tuple[Block, ...]] = field(default_factory=dict)
    # Le titre de chaque nœud, mis en forme (gras, liens…), par chemin du nœud.
    titles: Mapping[tuple[int, ...], tuple[Block, ...]] = field(default_factory=dict)
    # Les pages absentes vers lesquelles mènent des liens des titres ou des notes.
    missing_pages: frozenset[PageId] = frozenset()


class CreateMindMap:
    """Crée une carte sous une page, à un endroit de celle-ci (son lien y apparaît)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._create = CreateChildPage(repository)

    def __call__(self, workspace: str, parent_id: PageId, title: str, position: int, version: str) -> PageSummary:
        return self._create(workspace, parent_id, title, position, version, "", {TYPE_PROPERTY: MINDMAP_TYPE})


class OpenMindMap:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> MindMapView:
        page = _mindmap_page(self._repository, workspace, page_id)
        mindmap, version = self._repository.read_typed(workspace, page_id, MINDMAP_TYPE)
        nodes = list(_nodes(mindmap))
        blocks_of = lambda markdown: self._repository.blocks_of(workspace, page_id, markdown)  # noqa: E731
        notes = {path: blocks_of(node.note) for path, node in nodes if node.note}
        titles = {path: blocks_of(node.text) for path, node in nodes}
        linked = {target for blocks in (*notes.values(), *titles.values()) for target in page_links(blocks)}
        missing = frozenset(t for t in linked if not self._repository.page_exists(workspace, t))
        return MindMapView(page.summary, version, mindmap, notes, titles, missing)


class SaveMindMap:
    """Enregistre la carte entière, à condition que la page n'ait pas changé entre-temps ; rend la nouvelle version."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, mindmap: MindMap, version: str) -> str:
        _mindmap_page(self._repository, workspace, page_id)
        return self._repository.write_typed(workspace, page_id, MINDMAP_TYPE, mindmap, version)


def _nodes(mindmap: MindMap) -> Iterator[tuple[tuple[int, ...], Node]]:
    def visit(node: Node, path: tuple[int, ...]) -> Iterator[tuple[tuple[int, ...], Node]]:
        yield path, node
        for i, child in enumerate(node.children):
            yield from visit(child, (*path, i))

    for i, root in enumerate(mindmap.roots):
        yield from visit(root.node, (i,))


def _mindmap_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_mindmap(page):
        raise NotAMindMap(f"« {page.title} » n'est pas une carte mentale")
    return page


class ChangeMindMap:
    """Applique une opération (voir domain/mindmap.py : add_node, update_node…) à la version du moment de la carte,
    pour une IA qui ne suit pas les versions ; rend la carte modifiée et le chemin du nœud concerné."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._open = OpenMindMap(repository)

    def __call__(
        self, workspace: str, page_id: PageId, change: Callable[[MindMap], tuple[MindMap, Path | None]]
    ) -> tuple[MindMapView, Path | None]:
        current = self._open(workspace, page_id)
        changed, path = change(current.mindmap)
        self._repository.write_typed(workspace, page_id, MINDMAP_TYPE, changed, current.version)
        return self._open(workspace, page_id), path


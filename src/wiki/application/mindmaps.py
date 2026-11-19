"""Cartes mentales : un type de page du wiki (voir domain/mindmap.py). Une carte se crée sous une page, comme une
sous-page ; elle s'ouvre et s'enregistre entière."""

from __future__ import annotations

from dataclasses import dataclass

from wiki.application.ports import WorkspaceRepository
from wiki.application.use_cases import CreateChildPage
from wiki.domain.mindmap import MINDMAP_TYPE, TYPE_PROPERTY, MindMap, NotAMindMap, is_mindmap
from wiki.domain.model import Page, PageId, PageSummary


@dataclass(frozen=True)
class MindMapView:
    page: PageSummary
    version: str
    mindmap: MindMap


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
        mindmap, version = self._repository.read_mindmap(workspace, page_id)
        return MindMapView(page.summary, version, mindmap)


class SaveMindMap:
    """Enregistre la carte entière, à condition que la page n'ait pas changé entre-temps ; rend la nouvelle version."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, mindmap: MindMap, version: str) -> str:
        _mindmap_page(self._repository, workspace, page_id)
        return self._repository.write_mindmap(workspace, page_id, mindmap, version)


def _mindmap_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_mindmap(page):
        raise NotAMindMap(f"« {page.title} » n'est pas une carte mentale")
    return page

"""Cas d'usage de la lecture."""

from __future__ import annotations

from dataclasses import dataclass

from wiki.application.ports import WorkspaceRepository
from wiki.domain.model import Page, PageId, PageSummary, Workspace


@dataclass(frozen=True)
class PageView:
    page: Page
    breadcrumb: tuple[PageSummary, ...]
    children: tuple[PageSummary, ...]


class ListWorkspaces:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self) -> list[Workspace]:
        return self._repository.list_workspaces()


class GetWorkspace:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, name: str) -> Workspace:
        return self._repository.get_workspace(name)


class OpenPage:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> PageView:
        page = self._repository.get_page(workspace, page_id)
        ancestors = tuple(
            self._repository.get_page(workspace, ancestor).summary
            for ancestor in page_id.lineage[:-1]
        )
        return PageView(
            page=page,
            breadcrumb=(*ancestors, page.summary),
            children=tuple(self._repository.list_children(workspace, page_id)),
        )

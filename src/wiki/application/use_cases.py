"""Cas d'usage de la lecture."""

from __future__ import annotations

from dataclasses import dataclass

from wiki.application.ports import WorkspaceRepository
from wiki.domain.model import Page, PageId, PageSummary, Workspace, page_links


@dataclass(frozen=True)
class PageView:
    page: Page
    breadcrumb: tuple[PageSummary, ...]
    children: tuple[PageSummary, ...]
    missing_pages: frozenset[PageId] = frozenset()


@dataclass(frozen=True)
class PageTree:
    page: PageSummary
    children: tuple[PageTree, ...]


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


class GetPageTree:
    """Arborescence complète d'un workspace, depuis sa page principale."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str) -> PageTree:
        main_page = self._repository.get_workspace(workspace).main_page
        return self._subtree(workspace, self._repository.get_page(workspace, main_page).summary)

    def _subtree(self, workspace: str, page: PageSummary) -> PageTree:
        children = self._repository.list_children(workspace, page.id)
        return PageTree(page, tuple(self._subtree(workspace, child) for child in children))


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
            # Un lien vers une page absente ne mène nulle part.
            missing_pages=frozenset(
                target for target in page_links(page.blocks) if not self._repository.page_exists(workspace, target)
            ),
        )

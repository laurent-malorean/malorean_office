"""Stockage en mémoire pour tester les couches au-dessus de la persistance."""

from wiki.application.ports import PageNotFound, WorkspaceNotFound
from wiki.domain.model import Page, PageId, PageSummary, Paragraph, Span, Workspace


class InMemoryWorkspaceRepository:
    def __init__(self) -> None:
        self._workspaces: dict[str, Workspace] = {}
        self._pages: dict[tuple[str, PageId], Page] = {}

    def add_page(self, workspace: str, page_id: str, title: str, text: str = "") -> None:
        pid = PageId.parse(page_id)
        if pid.parent is None:
            self._workspaces[workspace] = Workspace(workspace, pid)
        blocks = (Paragraph((Span(text),)),) if text else ()
        self._pages[(workspace, pid)] = Page(pid, title, blocks)

    def set_blocks(self, workspace: str, page_id: str, blocks: tuple) -> None:
        pid = PageId.parse(page_id)
        page = self._pages[(workspace, pid)]
        self._pages[(workspace, pid)] = Page(pid, page.title, blocks)

    def page_exists(self, workspace: str, page_id: PageId) -> bool:
        return (workspace, page_id) in self._pages

    def list_workspaces(self) -> list[Workspace]:
        return sorted(self._workspaces.values(), key=lambda w: w.name)

    def get_workspace(self, name: str) -> Workspace:
        try:
            return self._workspaces[name]
        except KeyError:
            raise WorkspaceNotFound(name) from None

    def get_page(self, workspace: str, page_id: PageId) -> Page:
        self.get_workspace(workspace)
        try:
            return self._pages[(workspace, page_id)]
        except KeyError:
            raise PageNotFound(str(page_id)) from None

    def list_children(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        self.get_page(workspace, page_id)
        return sorted(
            (p.summary for (ws, pid), p in self._pages.items() if ws == workspace and pid.parent == page_id),
            key=lambda s: s.title,
        )

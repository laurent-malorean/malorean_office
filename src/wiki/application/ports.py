"""Interfaces que l'infrastructure doit implémenter."""

from __future__ import annotations

from typing import Protocol

from wiki.domain.model import Page, PageId, PageSummary, Workspace


class WorkspaceNotFound(LookupError):
    pass


class PageNotFound(LookupError):
    pass


class InvalidWorkspace(Exception):
    """Le contenu stocké ne respecte pas la structure d'un workspace."""


class WorkspaceRepository(Protocol):
    def list_workspaces(self) -> list[Workspace]:
        """Workspaces valides uniquement."""
        ...

    def get_workspace(self, name: str) -> Workspace: ...

    def get_page(self, workspace: str, page_id: PageId) -> Page: ...

    def page_exists(self, workspace: str, page_id: PageId) -> bool: ...

    def list_children(self, workspace: str, page_id: PageId) -> list[PageSummary]: ...

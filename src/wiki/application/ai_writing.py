"""Cas d'usage pour une IA (serveur MCP) : elle ne suit pas les versions, les opérations portent sur la version du
moment. Ses liens écrits avec le chemin d'une page sont corrigés, les liens cassés signalés, et ce qu'une réécriture
a fait disparaître lui est rapporté."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

from wiki.application.kanban_comments import signed_board
from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.ports import (
    Clock,
    LinkFix,
    WorkspaceRepository,
)
from wiki.application.reading import OpenPage, PageView
from wiki.application.writing import (
    CreateChildPage,
    EditBlocks,
    RemoveProperty,
    RenamePage,
    SetProperty,
)
from wiki.domain.editing import InsertBlock, replace_section, section_end
from wiki.domain.kanban import KANBAN_TYPE
from wiki.domain.model import (
    PageId,
    PageSource,
    PageSummary,
    clean_title,
    page_links,
    page_name,
)


@dataclass(frozen=True)
class PageReading:
    """Une page et son Markdown, pour une IA ; links : ses liens à corriger et ses liens cassés."""

    view: PageView
    source: PageSource
    links: LinkFix | None = None


class RenamePageNow:
    """Change le titre d'une page sur sa version du moment (pour une IA qui ne suit pas les versions)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._rename = RenamePage(repository)

    def __call__(self, workspace: str, page_id: PageId, title: str) -> PageSource:
        return self._rename(workspace, page_id, title, self._repository.get_page(workspace, page_id).version)


class ChangePropertyNow:
    """Ajoute, change ou retire (value None) une propriété texte sur la version du moment de la page
    (pour une IA qui ne suit pas les versions)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._set = SetProperty(repository)
        self._remove = RemoveProperty(repository)

    def __call__(self, workspace: str, page_id: PageId, name: str, value: str | None) -> PageSource:
        version = self._repository.get_page(workspace, page_id).version
        if value is None:
            return self._remove(workspace, page_id, name, version)
        return self._set(workspace, page_id, name, value, version)


@dataclass(frozen=True)
class Written:
    """version : celle de la page écrite ; removed : début des blocs disparus ; unlinked : sous-pages qui étaient
    liées et ne le sont plus (le wiki les affiche alors en bas de la page)."""

    version: str
    links: LinkFix
    removed: tuple[str, ...] = ()
    unlinked: tuple[PageSummary, ...] = ()


_EXCERPT = 80


_MAX_REMOVED = 20


def _written(before: PageView, after: PageView, links: LinkFix) -> Written:
    """Ce qu'une réécriture a fait perdre, pour que l'IA vérifie que c'était voulu."""
    remaining = Counter(after.page.block_sources)
    removed = []
    for chunk in before.page.block_sources:
        if remaining[chunk]:
            remaining[chunk] -= 1
        else:
            removed.append(chunk if len(chunk) <= _EXCERPT else chunk[:_EXCERPT] + "…")
    linked_before = page_links(before.page.blocks)
    unlinked = tuple(c for c in after.unlinked_children if c.id in linked_before)
    return Written(after.page.version, links, tuple(removed[:_MAX_REMOVED]), unlinked)


@dataclass(frozen=True)
class Created:
    page: PageSummary
    links: LinkFix


class AppendToPage:
    """Ajoute du Markdown à la fin d'une page, sur sa version du moment (pour une IA qui ne suit pas les versions)."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._edit = EditBlocks(repository)
        self._repository = repository
        self._clock = clock

    def __call__(
        self, workspace: str, page_id: PageId, markdown: str, section: str | None = None, author: str = ""
    ) -> Written:
        """section : titre sous lequel ajouter (à la fin de sa section) ; la fin de la page par défaut. author : qui
        écrit, pour signer les commentaires ajoutés à un Kanban."""
        page = self._repository.get_page(workspace, page_id)
        position = section_end(page.block_sources, section) if section else len(page.block_sources)
        links = self._repository.fix_links(workspace, page_id, markdown)
        chunks = InsertBlock(position, links.markdown).apply(page.block_sources)
        if (board := signed_board(self._repository, workspace, page, "\n\n".join(chunks), author, self._clock)) is not None:
            return Written(self._repository.write_typed(workspace, page_id, KANBAN_TYPE, board, page.version), links)
        view = self._edit(workspace, page_id, page.version, InsertBlock(position, links.markdown))
        return Written(view.page.version, links)


class ReplacePage:
    """Remplace tout le Markdown d'une page, à condition qu'elle n'ait pas changé entre-temps (pour une IA)."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._open = OpenPage(repository)
        self._clock = clock

    def __call__(self, workspace: str, page_id: PageId, markdown: str, version: str, author: str = "") -> Written:
        """author : qui écrit, pour signer les commentaires ajoutés à un Kanban."""
        before = self._open(workspace, page_id)
        links = self._repository.fix_links(workspace, page_id, markdown)
        if (board := signed_board(self._repository, workspace, before.page, links.markdown, author, self._clock)) is not None:
            self._repository.write_typed(workspace, page_id, KANBAN_TYPE, board, version)
        else:
            self._repository.write_source(workspace, page_id, links.markdown, version)
        return _written(before, self._open(workspace, page_id), links)


class ReplaceSection:
    """Remplace le contenu d'une section (sous un titre) sur la version du moment, sans toucher au reste de la page."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._open = OpenPage(repository)
        self._clock = clock

    def __call__(self, workspace: str, page_id: PageId, section: str, markdown: str, author: str = "") -> Written:
        """author : qui écrit, pour signer les commentaires ajoutés à un Kanban."""
        before = self._open(workspace, page_id)
        links = self._repository.fix_links(workspace, page_id, markdown)
        chunks = replace_section(before.page.block_sources, section, links.markdown)
        if (board := signed_board(self._repository, workspace, before.page, "\n\n".join(chunks), author, self._clock)) is not None:
            self._repository.write_typed(workspace, page_id, KANBAN_TYPE, board, before.page.version)
        else:
            self._repository.write_blocks(workspace, page_id, chunks, before.page.version)
        return _written(before, self._open(workspace, page_id), links)


class ReadPage:
    """Une page à lire par une IA : sa vue (titre, chemin, enfants) et son Markdown."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._open = OpenPage(repository)
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> PageReading:
        # Vue et Markdown d'une même lecture : jamais deux états de la page mêlés.
        view = self._open(workspace, page_id)
        links = self._repository.fix_links(workspace, page_id, view.page.markdown)
        return PageReading(view, PageSource(view.page.markdown, view.page.version), links)


class CreatePageAtEnd:
    """Crée une page enfant dont le lien s'ajoute à la fin de la page parente, ou à la fin d'une de ses sections
    (sous un titre), sur sa version du moment (pour une IA qui ne suit pas les versions)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._create = CreateChildPage(repository)
        self._repository = repository

    def __call__(
        self,
        workspace: str,
        parent_id: PageId,
        title: str,
        markdown: str = "",
        properties: Mapping[str, str] = {},
        section: str | None = None,
    ) -> Created:
        parent = self._repository.get_page(workspace, parent_id)
        position = section_end(parent.block_sources, section) if section else len(parent.block_sources)
        links = self._repository.fix_links(workspace, parent_id.child(page_name(clean_title(title))), markdown)
        child = self._create(workspace, parent_id, title, position, parent.version, links.markdown, properties)
        return Created(child, links)

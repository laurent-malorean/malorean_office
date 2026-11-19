"""Cas d'usage : modifier une page, à condition qu'elle n'ait pas changé entre-temps. Son Markdown, ses blocs, son titre,
ses propriétés ; créer une sous-page ou un workspace, joindre un fichier, écrire un lien, ranger une page sous une autre."""

from __future__ import annotations

from collections.abc import Mapping
from typing import BinaryIO

from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.action_comments import signed_action
from wiki.application.kanban_comments import signed_board
from wiki.application.ports import (
    Clock,
    PropertyNotFound,
    VersionConflict,
    WorkspaceRepository,
)
from wiki.application.reading import OpenPage, PageView
from wiki.domain.editing import BlockEdit, insert_block
from wiki.domain.crm import ACTION_TYPE
from wiki.domain.kanban import KANBAN_TYPE
from wiki.domain.model import (
    InvalidProperty,
    Page,
    PageId,
    PageSource,
    PageSummary,
    Property,
    Workspace,
    attachment_name,
    check_move,
    clean_property,
    clean_title,
    is_page_block,
    page_name,
)
from wiki.domain.page_types import check_can_have_sub_pages, check_editable_property


class SavePageSource:
    """Remplace tout le Markdown d'une page, à condition qu'elle n'ait pas changé entre-temps."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(self, workspace: str, page_id: PageId, markdown: str, version: str, author: str = "") -> PageSource:
        page = self._repository.get_page(workspace, page_id)
        if (board := signed_board(self._repository, workspace, page, markdown, author, self._clock)) is not None:
            self._repository.write_typed(workspace, page_id, KANBAN_TYPE, board, version)
            return self._repository.read_source(workspace, page_id)
        if (action := signed_action(page, markdown, author, self._clock)) is not None:
            self._repository.write_typed(workspace, page_id, ACTION_TYPE, action, version)
            return self._repository.read_source(workspace, page_id)
        return self._repository.write_source(workspace, page_id, markdown, version)


class RenamePage:
    """Change le titre affiché ; la page garde sa place et son identifiant, donc les liens restent valables."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, title: str, version: str) -> PageSource:
        return self._repository.write_title(workspace, page_id, clean_title(title), version)


class CreateWorkspace:
    """Crée un workspace et sa page principale, tous deux nommés d'après le titre donné."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, title: str) -> Workspace:
        title = clean_title(title)
        return self._repository.create_workspace(page_name(title), title)


class EditBlocks:
    """Applique une opération sur les blocs d'une page, à condition qu'elle n'ait pas changé entre-temps."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._open_page = OpenPage(repository)

    def __call__(self, workspace: str, page_id: PageId, version: str, edit: BlockEdit) -> PageView:
        page = self._repository.get_page(workspace, page_id)
        if page.version != version:
            raise VersionConflict(str(page_id))
        self._repository.write_blocks(workspace, page_id, edit.apply(page.block_sources), version)
        return self._open_page(workspace, page_id)


class CreateChildPage:
    """Comme dans Notion : la page enfant se crée à un endroit de la page, et son lien apparaît à cet endroit."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(
        self,
        workspace: str,
        parent_id: PageId,
        title: str,
        position: int,
        version: str,
        markdown: str = "",
        properties: Mapping[str, str] = {},
    ) -> PageSummary:
        """markdown, properties : contenu et propriétés de la nouvelle page, écrits en même temps qu'elle
        (jamais de page à moitié créée)."""
        title = clean_title(title)
        cleaned = dict(clean_property(name, value) for name, value in properties.items())
        child_id = parent_id.child(page_name(title))
        parent = self._repository.get_page(workspace, parent_id)
        check_can_have_sub_pages(parent)
        if parent.version != version:
            raise VersionConflict(str(parent_id))
        link = self._repository.link_markdown(parent_id, child_id, title)
        chunks = insert_block(parent.block_sources, position, link)
        self._repository.create_page(workspace, child_id, title, markdown, cleaned)
        try:
            self._repository.write_blocks(workspace, parent_id, chunks, version)
        except Exception:
            # La page d'origine a changé entre-temps : pas de page sans lien.
            self._repository.discard_page(workspace, child_id)
            raise
        return PageSummary(child_id, title)


class AttachFile:
    """Comme une page enfant : le fichier est rangé avec la page, et son bloc (un lien vers lui) apparaît
    à l'endroit choisi. Si la page a changé entre-temps, rien n'est gardé."""

    def __init__(self, repository: WorkspaceRepository, max_bytes: int) -> None:
        self._repository = repository
        self._max_bytes = max_bytes

    def __call__(
        self, workspace: str, page_id: PageId, filename: str, content: BinaryIO, position: int, version: str
    ) -> str:
        name = attachment_name(filename)
        page = self._repository.get_page(workspace, page_id)
        if page.version != version:
            raise VersionConflict(str(page_id))
        path = self._repository.save_attachment(workspace, page_id, name, content, self._max_bytes)
        link = self._repository.attachment_markdown(page_id, path, path.rsplit("/", 1)[-1])
        try:
            self._repository.write_blocks(workspace, page_id, insert_block(page.block_sources, position, link), version)
        except Exception:
            self._repository.discard_attachment(workspace, path)
            raise
        return path


class SetProperty:
    """Ajoute une propriété texte à une page, ou change sa valeur."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, name: str, value: str, version: str) -> PageSource:
        name, value = clean_property(name, value)
        page = self._repository.get_page(workspace, page_id)
        check_editable_property(page, name)
        existing = _property(page, name)
        if existing is not None and not existing.editable:
            raise InvalidProperty(f"« {name} » n'est pas un texte : elle ne se modifie pas ici")
        return self._repository.write_property(workspace, page_id, name, value, version)


class RemoveProperty:
    """Retire une propriété texte d'une page ; les autres (liste, date…) sont conservées."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, name: str, version: str) -> PageSource:
        page = self._repository.get_page(workspace, page_id)
        check_editable_property(page, name)
        existing = _property(page, name)
        if existing is None:
            raise PropertyNotFound(name)
        if not existing.editable:
            raise InvalidProperty(f"« {name} » n'est pas un texte : elle ne se supprime pas ici")
        return self._repository.write_property(workspace, page_id, name, None, version)


def _property(page: Page, name: str) -> Property | None:
    return next((p for p in page.properties if p.name == name), None)


class LinkToPage:
    """Le Markdown d'un lien vers une page existante, à écrire dans une autre page ; le texte est son titre."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, source: PageId, target: PageId) -> str:
        self._repository.get_page(workspace, source)
        title = self._repository.get_page(workspace, target).title
        return self._repository.link_markdown(source, target, title)


class MovePage:
    """Range une page sous une autre page, comme dans Notion : son bloc quitte l'ancienne page parente et
    apparaît à la fin de la nouvelle ; ses sous-pages, ses pièces jointes et les liens suivent.

    Dans cet ordre, pour qu'un arrêt du wiki entre deux écritures laisse toujours un lien qui mène à la page :
    déplacer (le lien de l'ancienne page parente suit), ajouter le lien à la nouvelle, retirer celui de l'ancienne."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, new_parent: PageId) -> PageSummary:
        check_move(page_id, new_parent)
        page = self._repository.get_page(workspace, page_id)
        check_can_have_sub_pages(self._repository.get_page(workspace, new_parent))  # inconnue : PageNotFound
        if page_id.parent == new_parent:
            return page.summary
        moved = self._repository.move_page(workspace, page_id, new_parent)
        destination = self._repository.get_page(workspace, new_parent)
        link = self._repository.link_markdown(new_parent, moved, page.title)
        self._repository.write_blocks(workspace, new_parent, (*destination.block_sources, link), destination.version)
        old_parent = self._repository.get_page(workspace, page_id.parent)
        kept = tuple(
            source for block, source in zip(old_parent.blocks, old_parent.block_sources, strict=True)
            if not is_page_block(block, moved)
        )
        if kept != old_parent.block_sources:
            self._repository.write_blocks(workspace, page_id.parent, kept, old_parent.version)
        return PageSummary(moved, page.title)

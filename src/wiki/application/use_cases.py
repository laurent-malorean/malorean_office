"""Cas d'usage : lecture et modification des pages."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import BinaryIO, Protocol

from wiki.application.ports import (
    AlreadyExists,
    LinkFix,
    Background,
    Download,
    FetchError,
    Fetcher,
    ForbiddenAddress,
    InvalidAddress,
    PageNotFound,
    Transcriber,
)
from wiki.application.ports import PropertyNotFound, TrashEntryNotFound, VersionConflict, WorkspaceRepository
from wiki.domain.kanban import KANBAN_TYPE, Board, is_kanban, sign_comments
from wiki.domain.page_types import check_can_have_sub_pages, check_editable_property
from wiki.domain.editing import BlockEdit, InsertBlock, insert_block, replace_section, section_end
from wiki.domain.model import (
    CannotDeleteMainPage,
    InvalidProperty,
    Page,
    PageId,
    PageOutline,
    PageSource,
    PageSummary,
    Property,
    TrashEntry,
    Workspace,
    clean_property,
    attachment_name,
    check_move,
    clean_title,
    file_links,
    is_page_block,
    order_by_links,
    order_children,
    page_links,
    page_name,
)
from wiki.domain.search import SearchMatch, match_outline, normalize, query_words


@dataclass(frozen=True)
class PageView:
    page: Page
    breadcrumb: tuple[PageSummary, ...]
    children: tuple[PageSummary, ...]
    missing_pages: frozenset[PageId] = frozenset()
    # Liens vers des fichiers joints absents (chemins dans le workspace).
    missing_files: frozenset[str] = frozenset()
    # Pages enfants sans lien dans le contenu de la page (par exemple, fichiers ajoutés à la main).
    unlinked_children: tuple[PageSummary, ...] = ()


@dataclass(frozen=True)
class PageReading:
    """Une page et son Markdown, pour une IA ; links : ses liens à corriger et ses liens cassés."""

    view: PageView
    source: PageSource
    links: LinkFix | None = None


@dataclass(frozen=True)
class PageTree:
    page: PageSummary
    children: tuple[PageTree, ...]
    # Vrai si la page a des sous-pages, même quand elles ne sont pas lues (branche repliée).
    has_children: bool = False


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

    def __call__(self, workspace: str, open: Collection[PageId] | None = None) -> PageTree:
        """D'après le titre et les liens de chaque page : aucune page n'est ouverte en entier. Avec open, seules
        ces pages montrent leurs sous-pages : le reste du wiki n'est pas lu, quelle que soit sa taille."""
        if open is not None:
            return self._branches(workspace, set(open))
        outline = self._repository.outline(workspace)
        children: dict[PageId, list[PageOutline]] = {}
        for page in outline[1:]:
            children.setdefault(page.summary.id.parent, []).append(page)

        def subtree(page: PageOutline) -> PageTree:
            by_id = {child.summary.id: child for child in children.get(page.summary.id, [])}
            ordered = order_by_links((child.summary for child in by_id.values()), page.links)
            return PageTree(page.summary, tuple(subtree(by_id[child.id]) for child in ordered), bool(ordered))

        return subtree(outline[0])

    def _branches(self, workspace: str, open: set[PageId]) -> PageTree:
        def branch(page: PageSummary) -> PageTree:
            if page.id not in open:
                return PageTree(page, (), self._repository.has_children(workspace, page.id))
            children = _children(self._repository, workspace, self._repository.get_page(workspace, page.id))
            return PageTree(page, tuple(branch(child) for child in children), bool(children))

        main_page = self._repository.get_workspace(workspace).main_page
        return branch(self._repository.get_page(workspace, main_page).summary)


@dataclass(frozen=True)
class Branch:
    """Une page de l'arborescence de la barre latérale ; has_branches : une de ses sous-pages a des sous-pages."""

    page: PageSummary
    has_branches: bool


@dataclass(frozen=True)
class BranchView:
    page: PageSummary
    children: tuple[Branch, ...]


class GetBranch:
    """Une branche de l'arborescence : les sous-pages de la page qui ont elles-mêmes des sous-pages, dans l'ordre de
    la page. Une branche à la fois : on déplie la page pour voir la suite, quelle que soit la taille du wiki."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> BranchView:
        page = self._repository.get_page(workspace, page_id)
        children = [c for c in _children(self._repository, workspace, page) if self._repository.has_children(workspace, c.id)]
        return BranchView(page.summary, tuple(Branch(c, self._repository.has_branches(workspace, c.id)) for c in children))


def _children(repository: WorkspaceRepository, workspace: str, page: Page) -> list[PageSummary]:
    """Les pages enfants, dans l'ordre de leurs liens dans la page."""
    return order_children(repository.list_children(workspace, page.id), page.blocks)


class OpenPage:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> PageView:
        page = self._repository.get_page(workspace, page_id)
        ancestors = tuple(
            self._repository.get_page(workspace, ancestor).summary
            for ancestor in page_id.lineage[:-1]
        )
        children = tuple(_children(self._repository, workspace, page))
        linked = page_links(page.blocks)
        return PageView(
            page=page,
            breadcrumb=(*ancestors, page.summary),
            children=children,
            unlinked_children=tuple(child for child in children if child.id not in linked),
            # Un lien vers une page absente ne mène nulle part.
            missing_pages=frozenset(
                target for target in linked if not self._repository.page_exists(workspace, target)
            ),
            missing_files=frozenset(
                path for path in file_links(page.blocks) if not self._repository.attachment_exists(workspace, path)
            ),
        )


class SearchPages:
    """Recherche dans toutes les pages d'un workspace, meilleurs résultats d'abord."""

    LIMIT = 20

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, query: str) -> list[SearchMatch]:
        words = query_words(query)
        if not words:
            self._repository.get_workspace(workspace)
            return []
        matches = [match for page in self._repository.outline(workspace) if (match := match_outline(page, words))]
        matches.sort(key=lambda m: (-m.score, m.page.title.casefold()))
        return matches[: self.LIMIT]


@dataclass(frozen=True)
class FoundPage:
    id: PageId
    title: str
    path: str  # titres des pages parentes, « Accueil › Architecture »


class FindPages:
    """Pages dont le titre (ou celui d'une page parente) contient tous les mots, sans majuscules ni accents :
    celles dont le titre les contient d'abord, puis dans l'ordre de leur chemin. Pour choisir une page."""

    LIMIT = 20

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, query: str, limit: int = LIMIT, in_path: bool = True) -> list[FoundPage]:
        words = query_words(query)
        titles = {page.summary.id: page.summary.title for page in self._repository.outline(workspace)}
        found = []
        for page_id, title in titles.items():
            path = " › ".join(titles[a] for a in page_id.lineage[:-1] if a in titles)
            in_title, path_words = normalize(title), normalize(path) if in_path else ""
            if all(word in in_title or word in path_words for word in words):
                in_title_only = all(word in in_title for word in words)
                found.append((not in_title_only, normalize(f"{path} › {title}"), FoundPage(page_id, title, path)))
        found.sort(key=lambda item: item[:2])
        return [page for *_, page in found[:limit]]


class GetPageSource:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> PageSource:
        return self._repository.read_source(workspace, page_id)


class SavePageSource:
    """Remplace tout le Markdown d'une page, à condition qu'elle n'ait pas changé entre-temps."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, markdown: str, version: str, author: str = "") -> PageSource:
        page = self._repository.get_page(workspace, page_id)
        if (board := signed_board(self._repository, workspace, page, markdown, author)) is not None:
            self._repository.write_typed(workspace, page_id, KANBAN_TYPE, board, version)
            return self._repository.read_source(workspace, page_id)
        return self._repository.write_source(workspace, page_id, markdown, version)


def comment_time() -> str:
    """L'heure d'un commentaire de Kanban, celle du wiki : « AAAA-MM-JJ HH:MM »."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def signed_board(
    repository: WorkspaceRepository, workspace: str, page: Page, markdown: str, author: str
) -> Board | None:
    """Pour un Kanban écrit en Markdown : le tableau à enregistrer, ses nouveaux commentaires signés author et datés
    par le wiki ; ForeignComment si le commentaire de quelqu'un d'autre change. None pour une autre page."""
    if not is_kanban(page):
        return None
    before, _ = repository.read_typed(workspace, page.id, KANBAN_TYPE)
    return sign_comments(before, repository.typed_of(KANBAN_TYPE, markdown), author, comment_time())


class RenamePage:
    """Change le titre affiché ; la page garde sa place et son identifiant, donc les liens restent valables."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, title: str, version: str) -> PageSource:
        return self._repository.write_title(workspace, page_id, clean_title(title), version)


class RenamePageNow:
    """Change le titre d'une page sur sa version du moment (pour une IA qui ne suit pas les versions)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._rename = RenamePage(repository)

    def __call__(self, workspace: str, page_id: PageId, title: str) -> PageSource:
        return self._rename(workspace, page_id, title, self._repository.get_page(workspace, page_id).version)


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


def _property(page: Page, name: str) -> Property | None:
    return next((p for p in page.properties if p.name == name), None)


class DeletePage:
    """Envoie une page et ses pages enfants dans la corbeille ; les liens vers elles ne mènent plus nulle part."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> TrashEntry:
        if page_id == self._repository.get_workspace(workspace).main_page:
            raise CannotDeleteMainPage("la page principale ne peut pas être supprimée")
        return self._repository.trash_page(workspace, page_id)


class ListTrash:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str) -> list[TrashEntry]:
        return self._repository.list_trash(workspace)


class PurgeTrash:
    """Supprime pour de bon des entrées de la corbeille : toutes, ou aucune si l'une n'y est pas."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, entry_ids: list[str]) -> None:
        present = {e.id for e in self._repository.list_trash(workspace)}
        for entry_id in entry_ids:
            if entry_id not in present:
                raise TrashEntryNotFound(entry_id)
        for entry_id in dict.fromkeys(entry_ids):
            self._repository.purge_trash(workspace, entry_id)


class RestorePage:
    """Restaure une page avec ses enfants : à sa place si sa page parente existe, sinon sous la page principale
    (ses liens, et ceux de ses enfants, sont alors récrits pour mener aux mêmes pages)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, entry_id: str) -> PageId:
        entry = next((e for e in self._repository.list_trash(workspace) if e.id == entry_id), None)
        if entry is None:
            raise TrashEntryNotFound(entry_id)
        parent = entry.original.parent
        if parent is None or not self._repository.page_exists(workspace, parent):
            parent = self._repository.get_workspace(workspace).main_page
        return self._repository.restore_page(workspace, entry_id, parent)


class GetBacklinks:
    """Les pages qui contiennent un lien vers cette page (elle-même exceptée)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        self._repository.get_page(workspace, page_id)
        return sorted(
            (
                page.summary
                for page in self._repository.outline(workspace)
                if page.summary.id != page_id and page_id in page.links
            ),
            key=lambda summary: summary.title.casefold(),
        )


class LinkToPage:
    """Le Markdown d'un lien vers une page existante, à écrire dans une autre page ; le texte est son titre."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, source: PageId, target: PageId) -> str:
        self._repository.get_page(workspace, source)
        title = self._repository.get_page(workspace, target).title
        return self._repository.link_markdown(source, target, title)


# --- Écriture par une IA : ses liens écrits avec le chemin d'une page sont corrigés, les liens cassés signalés ---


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

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._edit = EditBlocks(repository)
        self._repository = repository

    def __call__(
        self, workspace: str, page_id: PageId, markdown: str, section: str | None = None, author: str = ""
    ) -> Written:
        """section : titre sous lequel ajouter (à la fin de sa section) ; la fin de la page par défaut. author : qui
        écrit, pour signer les commentaires ajoutés à un Kanban."""
        page = self._repository.get_page(workspace, page_id)
        position = section_end(page.block_sources, section) if section else len(page.block_sources)
        links = self._repository.fix_links(workspace, page_id, markdown)
        chunks = InsertBlock(position, links.markdown).apply(page.block_sources)
        if (board := signed_board(self._repository, workspace, page, "\n\n".join(chunks), author)) is not None:
            return Written(self._repository.write_typed(workspace, page_id, KANBAN_TYPE, board, page.version), links)
        view = self._edit(workspace, page_id, page.version, InsertBlock(position, links.markdown))
        return Written(view.page.version, links)


class ReplacePage:
    """Remplace tout le Markdown d'une page, à condition qu'elle n'ait pas changé entre-temps (pour une IA)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._open = OpenPage(repository)

    def __call__(self, workspace: str, page_id: PageId, markdown: str, version: str, author: str = "") -> Written:
        """author : qui écrit, pour signer les commentaires ajoutés à un Kanban."""
        before = self._open(workspace, page_id)
        links = self._repository.fix_links(workspace, page_id, markdown)
        if (board := signed_board(self._repository, workspace, before.page, links.markdown, author)) is not None:
            self._repository.write_typed(workspace, page_id, KANBAN_TYPE, board, version)
        else:
            self._repository.write_source(workspace, page_id, links.markdown, version)
        return _written(before, self._open(workspace, page_id), links)


class ReplaceSection:
    """Remplace le contenu d'une section (sous un titre) sur la version du moment, sans toucher au reste de la page."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._open = OpenPage(repository)

    def __call__(self, workspace: str, page_id: PageId, section: str, markdown: str, author: str = "") -> Written:
        """author : qui écrit, pour signer les commentaires ajoutés à un Kanban."""
        before = self._open(workspace, page_id)
        links = self._repository.fix_links(workspace, page_id, markdown)
        chunks = replace_section(before.page.block_sources, section, links.markdown)
        if (board := signed_board(self._repository, workspace, before.page, "\n\n".join(chunks), author)) is not None:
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


# --- Importer un PDF depuis son adresse ---

TRANSCRIPT_PENDING = "_Transcription en cours…_"
TRANSCRIPT_EMPTY = "_Aucun texte trouvé dans ce PDF (PDF scanné ? pas de reconnaissance de caractères)._"
_PDF_SIGNATURE = b"%PDF-"


class NotAPdf(ValueError):
    pass


# Origine du texte d'une page importée : le wiki l'a récupéré lui-même, ou une IA l'a fourni (souvent incomplet).
TRANSCRIPT_PROPERTY = "transcript"
TRANSCRIPT_BY_WIKI = "wiki"
TRANSCRIPT_BY_AI = "ia"


def is_pdf(download: Download) -> bool:
    """Reconnu à sa signature, pas au type annoncé par le site."""
    signature = download.content.read(len(_PDF_SIGNATURE))
    download.content.seek(0)
    return signature == _PDF_SIGNATURE


def _check_new_page(repository: WorkspaceRepository, workspace: str, parent_id: PageId, title: str, version: str) -> str:
    """Avant tout téléchargement : un titre déjà pris ou une page changée entre-temps ne coûtent rien."""
    title = clean_title(title)
    if repository.get_page(workspace, parent_id).version != version:
        raise VersionConflict(str(parent_id))
    if repository.page_exists(workspace, parent_id.child(page_name(title))):
        raise AlreadyExists(page_name(title))
    return title


class ImportPdf:
    """Crée une page enfant « source, Raw, Transcript » à partir de l'adresse d'un PDF : la source dans les
    propriétés, le PDF joint sous « Raw », sa transcription en Markdown sous « Transcript ». La page est
    créée tout de suite ; la transcription, longue sur un petit ordinateur, se fait en arrière-plan."""

    def __init__(
        self,
        repository: WorkspaceRepository,
        fetcher: Fetcher,
        transcriber: Transcriber,
        background: Background,
        max_bytes: int,
    ) -> None:
        self._repository = repository
        self._fetcher = fetcher
        self._transcriber = transcriber
        self._background = background
        self._max_bytes = max_bytes
        self._create = CreateChildPage(repository)

    def __call__(
        self, workspace: str, parent_id: PageId, url: str, title: str, position: int, version: str
    ) -> PageSummary:
        title = _check_new_page(self._repository, workspace, parent_id, title, version)
        with self._fetcher.fetch(url, self._max_bytes) as download:
            if not is_pdf(download):
                raise NotAPdf("seulement les PDF pour l'instant")
            return self.from_download(workspace, parent_id, url, title, position, version, download)

    def from_download(
        self, workspace: str, parent_id: PageId, url: str, title: str, position: int, version: str, download: Download
    ) -> PageSummary:
        """Le PDF déjà téléchargé (titre et version déjà vérifiés)."""
        name = attachment_name(_pdf_name(download.filename))
        child_id = parent_id.child(page_name(title))
        raw = self._repository.attachment_markdown(child_id, f"{child_id}/{name}", name)
        child = self._create(
            workspace, parent_id, title, position, version,
            f"## Raw\n\n{raw}\n\n## Transcript\n\n{TRANSCRIPT_PENDING}",
            {"source": url, TRANSCRIPT_PROPERTY: TRANSCRIPT_BY_WIKI},
        )
        path = self._repository.save_attachment(workspace, child.id, name, download.content, self._max_bytes)
        self._background.run(lambda: self._transcribe(workspace, child.id, path))
        return child

    def _transcribe(self, workspace: str, page_id: PageId, path: str) -> None:
        try:
            text = self._transcriber.transcribe(self._repository.attachment_file(workspace, path)).strip()
        except Exception as error:  # noqa: BLE001 — l'échec est écrit dans la page, pour la personne
            text = f"Échec de la transcription : {error}"
        _replace_pending(self._repository, workspace, page_id, text or TRANSCRIPT_EMPTY)


def _replace_pending(repository: WorkspaceRepository, workspace: str, page_id: PageId, text: str) -> None:
    """Remplace le message d'attente ; la page a pu être modifiée entre-temps (on réessaie), ou supprimée."""
    for _ in range(5):
        try:
            source = repository.read_source(workspace, page_id)
        except PageNotFound:
            return
        if TRANSCRIPT_PENDING not in source.markdown:
            return
        try:
            repository.write_source(
                workspace, page_id, source.markdown.replace(TRANSCRIPT_PENDING, text, 1), source.version
            )
            return
        except VersionConflict:
            continue


def _pdf_name(filename: str) -> str:
    return filename if filename.lower().endswith(".pdf") else f"{filename}.pdf"


class ImportPdfAtEnd:
    """Pour une IA : la page se crée à la fin de la page indiquée (la page principale à défaut),
    sur sa version du moment."""

    def __init__(self, import_pdf: ImportPdf, repository: WorkspaceRepository) -> None:
        self._import = import_pdf
        self._repository = repository

    def __call__(self, workspace: str, url: str, title: str, parent_id: PageId | None = None) -> PageSummary:
        parent_id = parent_id or self._repository.get_workspace(workspace).main_page
        parent = self._repository.get_page(workspace, parent_id)
        return self._import(workspace, parent_id, url, title, len(parent.block_sources), parent.version)


# --- Importer une page web depuis son adresse ---


class NotAWebPage(ValueError):
    pass


class Extractor(Protocol):
    def extract(self, content: bytes, url: str) -> str: ...


class Browser(Protocol):
    """Affiche une page comme un navigateur (JavaScript exécuté) ; rend son HTML. FetchError si impossible."""

    def render(self, url: str) -> bytes: ...


@dataclass(frozen=True)
class ImportResult:
    page: PageSummary
    content_imported: bool
    # Pourquoi le contenu n'a pas été récupéré (None s'il l'a été).
    reason: str | None = None
    # PDF : la transcription se fait en arrière-plan, quelques instants plus tard.
    pending: bool = False


_TEXT_TYPES = {"text/plain", "text/markdown", "text/x-markdown"}
_HTML_TYPES = {"text/html", "application/xhtml+xml", ""}


class ImportPage:
    """Crée une page enfant à partir d'une adresse, avec sa source en propriété. Le contenu principal de la page
    (sans menus ni publicités) va sous « Transcript » quand le wiki peut le récupérer ; sinon, la page est créée
    quand même et la réponse dit pourquoi (une IA peut alors fournir son transcript). Un PDF est importé comme tel.
    Avec un navigateur (fonctionnalité facultative), une page sans texte est réessayée en l'affichant : c'est le cas
    des pages construites en JavaScript."""

    def __init__(
        self,
        repository: WorkspaceRepository,
        fetcher: Fetcher,
        extractor: Extractor,
        import_pdf: ImportPdf,
        max_bytes: int,
        browser: Browser | None = None,
    ) -> None:
        self._repository = repository
        self._fetcher = fetcher
        self._extractor = extractor
        self._import_pdf = import_pdf
        self._max_bytes = max_bytes
        self._browser = browser
        self._create = CreateChildPage(repository)

    def __call__(
        self, workspace: str, parent_id: PageId, url: str, title: str, position: int, version: str
    ) -> ImportResult:
        title = _check_new_page(self._repository, workspace, parent_id, title, version)
        try:
            download = self._fetcher.fetch(url, self._max_bytes)
        except (InvalidAddress, ForbiddenAddress):
            raise  # adresse refusée : rien n'est créé
        except FetchError as error:
            return self._without_content(workspace, parent_id, url, title, position, version, _reason(error))
        with download:
            if is_pdf(download):
                page = self._import_pdf.from_download(workspace, parent_id, url, title, position, version, download)
                return ImportResult(page, True, pending=True)
            if download.content_type in _TEXT_TYPES:
                markdown = download.content.read().decode("utf-8", errors="replace").strip()
            elif download.content_type in _HTML_TYPES:
                markdown = self._extractor.extract(download.content.read(), url).strip()
            else:
                raise NotAWebPage(f"ce n'est pas une page web ({download.content_type})")
        reason = "page construite en JavaScript, ou sans texte : son contenu n'est pas dans ce qu'envoie le site"
        if not markdown and self._browser is not None and download.content_type in _HTML_TYPES:
            try:
                markdown = self._extractor.extract(self._browser.render(url), url).strip()
            except FetchError as error:
                reason = f"page construite en JavaScript, et le navigateur n'a pas pu l'afficher ({error})"
        if not markdown:
            return self._without_content(workspace, parent_id, url, title, position, version, reason)
        page = self._create(
            workspace, parent_id, title, position, version,
            f"## Transcript\n\n{markdown}", {"source": url, TRANSCRIPT_PROPERTY: TRANSCRIPT_BY_WIKI},
        )
        return ImportResult(page, True)

    def _without_content(
        self, workspace: str, parent_id: PageId, url: str, title: str, position: int, version: str, reason: str
    ) -> ImportResult:
        page = self._create(
            workspace, parent_id, title, position, version,
            f"## Transcript\n\n_Contenu non récupéré : {reason}._", {"source": url},
        )
        return ImportResult(page, False, reason)


def _reason(error: FetchError) -> str:
    match error.status:
        case None:
            return f"site injoignable ({error})"
        case 401 | 407:
            return "connexion requise : la page n'est accessible qu'avec un compte"
        case 403 | 429 | 503:
            return f"le site refuse les robots, ou demande un compte (réponse {error.status})"
        case 404 | 410:
            return f"page introuvable (réponse {error.status})"
        case status:
            return f"le site répond {status}"


class ImportPageAtEnd:
    """Pour une IA : la page se crée à la fin de la page indiquée (la page principale à défaut)."""

    def __init__(self, import_page: ImportPage, repository: WorkspaceRepository) -> None:
        self._import = import_page
        self._repository = repository

    def __call__(self, workspace: str, url: str, title: str, parent_id: PageId | None = None) -> ImportResult:
        parent_id = parent_id or self._repository.get_workspace(workspace).main_page
        parent = self._repository.get_page(workspace, parent_id)
        return self._import(workspace, parent_id, url, title, len(parent.block_sources), parent.version)


_TRANSCRIPT_HEADING = re.compile(r"^##\s+Transcript\s*$")
_LEVEL_2_HEADING = re.compile(r"^##(?!#)\s")


class SetTranscript:
    """Pour une IA qui a lu la page elle-même : son texte remplace la section « Transcript » (ajoutée à la fin si
    la page n'en a pas), et la page indique que le transcript vient d'une IA."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, markdown: str) -> PageSource:
        for _ in range(5):  # la page a pu changer entre la lecture et l'écriture
            source = self._repository.read_source(workspace, page_id)
            try:
                written = self._repository.write_source(
                    workspace, page_id, _with_transcript(source.markdown, markdown.strip()), source.version
                )
                break
            except VersionConflict:
                continue
        else:
            raise VersionConflict(str(page_id))
        return self._repository.write_property(
            workspace, page_id, TRANSCRIPT_PROPERTY, TRANSCRIPT_BY_AI, written.version
        )


def _with_transcript(markdown: str, transcript: str) -> str:
    lines = markdown.strip("\n").split("\n") if markdown.strip() else []
    start = next((i for i, line in enumerate(lines) if _TRANSCRIPT_HEADING.match(line)), None)
    if start is None:
        return "\n\n".join(part for part in (markdown.strip("\n"), f"## Transcript\n\n{transcript}") if part)
    end = next((i for i in range(start + 1, len(lines)) if _LEVEL_2_HEADING.match(lines[i])), len(lines))
    after = "\n".join(lines[end:])
    before = "\n".join(lines[:start])
    section = f"## Transcript\n\n{transcript}"
    return "\n\n".join(part for part in (before.strip("\n"), section, after.strip("\n")) if part)


class MovePage:
    """Range une page sous une autre page, comme dans Notion : son bloc quitte l'ancienne page parente et
    apparaît à la fin de la nouvelle ; ses sous-pages, ses pièces jointes et les liens suivent."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, new_parent: PageId) -> PageSummary:
        check_move(page_id, new_parent)
        page = self._repository.get_page(workspace, page_id)
        check_can_have_sub_pages(self._repository.get_page(workspace, new_parent))  # inconnue : PageNotFound
        if page_id.parent == new_parent:
            return page.summary
        old_parent = self._repository.get_page(workspace, page_id.parent)
        kept = tuple(
            source for block, source in zip(old_parent.blocks, old_parent.block_sources, strict=True)
            if not is_page_block(block, page_id)
        )
        if kept != old_parent.block_sources:
            self._repository.write_blocks(workspace, page_id.parent, kept, old_parent.version)
        try:
            moved = self._repository.move_page(workspace, page_id, new_parent)
        except Exception:
            # Déplacement refusé (nom pris…) : le bloc revient dans l'ancienne page parente.
            current = self._repository.get_page(workspace, page_id.parent)
            if kept != old_parent.block_sources:
                self._repository.write_blocks(workspace, page_id.parent, old_parent.block_sources, current.version)
            raise
        destination = self._repository.get_page(workspace, new_parent)
        link = self._repository.link_markdown(new_parent, moved, page.title)
        self._repository.write_blocks(workspace, new_parent, (*destination.block_sources, link), destination.version)
        return PageSummary(moved, page.title)

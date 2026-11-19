"""Cas d'usage : lecture et modification des pages."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import BinaryIO

from wiki.application.ports import (
    AlreadyExists,
    Background,
    Fetcher,
    PageNotFound,
    Transcriber,
)
from wiki.application.ports import PropertyNotFound, TrashEntryNotFound, VersionConflict, WorkspaceRepository
from wiki.domain.editing import BlockEdit, InsertBlock, insert_block
from wiki.domain.model import (
    CannotDeleteMainPage,
    InvalidProperty,
    Page,
    PageId,
    PageSource,
    PageSummary,
    Property,
    TrashEntry,
    Workspace,
    clean_property,
    attachment_name,
    clean_title,
    file_links,
    order_children,
    page_links,
    page_name,
)
from wiki.domain.search import SearchMatch, match_page, query_words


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
    """Une page et son Markdown, pour une IA."""

    view: PageView
    source: PageSource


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
        return self._subtree(workspace, self._repository.get_page(workspace, main_page))

    def _subtree(self, workspace: str, page: Page) -> PageTree:
        children = _children(self._repository, workspace, page)
        return PageTree(
            page.summary,
            tuple(self._subtree(workspace, self._repository.get_page(workspace, child.id)) for child in children),
        )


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
        matches = [match for page in _all_pages(self._repository, workspace) if (match := match_page(page, words))]
        matches.sort(key=lambda m: (-m.score, m.page.title.casefold()))
        return matches[: self.LIMIT]


def _all_pages(repository: WorkspaceRepository, workspace: str) -> Iterator[Page]:
    """Toutes les pages d'un workspace, de la page principale aux plus profondes."""

    def visit(page_id: PageId) -> Iterator[Page]:
        yield repository.get_page(workspace, page_id)
        for child in repository.list_children(workspace, page_id):
            yield from visit(child.id)

    return visit(repository.get_workspace(workspace).main_page)


class GetPageSource:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> PageSource:
        return self._repository.read_source(workspace, page_id)


class SavePageSource:
    """Remplace tout le Markdown d'une page, à condition qu'elle n'ait pas changé entre-temps."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, markdown: str, version: str) -> PageSource:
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
        existing = _property(self._repository.get_page(workspace, page_id), name)
        if existing is not None and not existing.editable:
            raise InvalidProperty(f"« {name} » n'est pas un texte : elle ne se modifie pas ici")
        return self._repository.write_property(workspace, page_id, name, value, version)


class RemoveProperty:
    """Retire une propriété texte d'une page ; les autres (liste, date…) sont conservées."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, name: str, version: str) -> PageSource:
        existing = _property(self._repository.get_page(workspace, page_id), name)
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
                for page in _all_pages(self._repository, workspace)
                if page.id != page_id and page_id in page_links(page.blocks)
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


class SearchEverywhere:
    """Recherche dans tous les workspaces (ou un seul) : chaque résultat dit de quel workspace il vient."""

    LIMIT = 20

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._search = SearchPages(repository)

    def __call__(self, query: str, workspace: str | None = None) -> list[tuple[str, SearchMatch]]:
        names = [workspace] if workspace else [w.name for w in self._repository.list_workspaces()]
        found = [(name, match) for name in names for match in self._search(name, query)]
        found.sort(key=lambda item: (-item[1].score, item[1].page.title.casefold()))
        return found[: self.LIMIT]


class AppendToPage:
    """Ajoute du Markdown à la fin d'une page, sur sa version du moment (pour une IA qui ne suit pas les versions)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._edit = EditBlocks(repository)
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, markdown: str) -> PageView:
        page = self._repository.get_page(workspace, page_id)
        return self._edit(workspace, page_id, page.version, InsertBlock(len(page.block_sources), markdown))


class ReadPage:
    """Une page à lire par une IA : sa vue (titre, chemin, enfants) et son Markdown."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._open = OpenPage(repository)

    def __call__(self, workspace: str, page_id: PageId) -> PageReading:
        # Vue et Markdown d'une même lecture : jamais deux états de la page mêlés.
        view = self._open(workspace, page_id)
        return PageReading(view, PageSource(view.page.markdown, view.page.version))


class CreatePageAtEnd:
    """Crée une page enfant dont le lien s'ajoute à la fin de la page parente, sur sa version du moment
    (pour une IA qui ne suit pas les versions)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._create = CreateChildPage(repository)
        self._repository = repository

    def __call__(
        self, workspace: str, parent_id: PageId, title: str, markdown: str = "", properties: Mapping[str, str] = {}
    ) -> PageSummary:
        parent = self._repository.get_page(workspace, parent_id)
        return self._create(
            workspace, parent_id, title, len(parent.block_sources), parent.version, markdown, properties
        )


# --- Importer un PDF depuis son adresse ---

TRANSCRIPT_PENDING = "_Transcription en cours…_"
TRANSCRIPT_EMPTY = "_Aucun texte trouvé dans ce PDF (PDF scanné ? pas de reconnaissance de caractères)._"
_PDF_SIGNATURE = b"%PDF-"


class NotAPdf(ValueError):
    pass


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
        title = clean_title(title)
        # Avant de télécharger : un titre déjà pris ou une page changée entre-temps ne coûtent rien.
        if self._repository.get_page(workspace, parent_id).version != version:
            raise VersionConflict(str(parent_id))
        if self._repository.page_exists(workspace, parent_id.child(page_name(title))):
            raise AlreadyExists(page_name(title))
        with self._fetcher.fetch(url, self._max_bytes) as download:
            if download.content.read(len(_PDF_SIGNATURE)) != _PDF_SIGNATURE:
                raise NotAPdf("seulement les PDF pour l'instant")
            download.content.seek(0)
            name = attachment_name(_pdf_name(download.filename))
            child_id = parent_id.child(page_name(title))
            expected = f"{child_id}/{name}"
            raw = self._repository.attachment_markdown(child_id, expected, name)
            child = self._create(
                workspace, parent_id, title, position, version,
                f"## Raw\n\n{raw}\n\n## Transcript\n\n{TRANSCRIPT_PENDING}", {"source": url},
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

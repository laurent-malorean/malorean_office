"""Les pages : les lire, les écrire (Markdown, blocs, titre, propriétés, fichier entier), les créer, leurs enfants."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from wiki.application.ports import AlreadyExists, InvalidWorkspace, PageNotFound, WorkspaceNotFound
from wiki.domain.crm import HEADING_TITLE_TYPES, is_fiche_folder
from wiki.domain.mindmap import MINDMAP_TYPE
from wiki.domain.model import TYPE_PROPERTY, Block, Page, PageId, PageSource, PageSummary
from wiki.infrastructure.markdown_fs.files import WikiFiles, _EXTENSION, _is_page_file, _version, _write_atomically
from wiki.infrastructure.markdown_fs.front_matter import read_properties, with_property, with_title, with_yaml_property, without_property
from wiki.infrastructure.markdown_fs.markdown_parser import parse_document, split_front_matter, split_header
from wiki.infrastructure.markdown_fs.markdown_writer import assemble
from wiki.infrastructure.markdown_fs.mindmap_format import mindmap_retitled, with_mindmap_heading
from wiki.infrastructure.markdown_fs.page_links import resolve_href
from wiki.infrastructure.markdown_fs.title_line import keeps_title_in_text, new_page_text, split_title, with_heading_title, with_text


class PageFiles(WikiFiles):
    def get_page(self, workspace: str, page_id: PageId) -> Page:
        return self._load(self._page_file(workspace, page_id), page_id)

    def read_source(self, workspace: str, page_id: PageId) -> PageSource:
        page = self._load(self._page_file(workspace, page_id), page_id)
        return PageSource(page.markdown, page.version)

    def read_file(self, workspace: str, page_id: PageId) -> str:
        return self._page_file(workspace, page_id).read_text(encoding="utf-8")

    def blocks_of(self, workspace: str, page_id: PageId, markdown: str) -> tuple[Block, ...]:
        return parse_document(markdown, resolve_link=lambda href: resolve_href(page_id, href))[0]

    def write_source(self, workspace: str, page_id: PageId, markdown: str, expected_version: str) -> PageSource:
        def replace_body(text: str) -> str:
            meta, _ = split_front_matter(text)
            if meta.get("type") in HEADING_TITLE_TYPES:  # le titre est dans le texte : seul ce qui le suit est remplacé
                title = split_title(meta, split_header(text)[1], "")[0]
                return with_text(with_heading_title(text, title), markdown.strip("\n"))
            header, _ = split_header(text)
            body = markdown.strip("\n")
            return header + (body + "\n" if body else "")

        return self._rewrite(workspace, page_id, expected_version, replace_body)

    def write_blocks(
        self, workspace: str, page_id: PageId, chunks: tuple[str, ...], expected_version: str
    ) -> PageSource:
        return self.write_source(workspace, page_id, assemble(chunks), expected_version)

    def write_title(self, workspace: str, page_id: PageId, title: str, expected_version: str) -> PageSource:
        def replace_title(text: str) -> str:
            meta = split_front_matter(text)[0]
            if meta.get(TYPE_PROPERTY) == MINDMAP_TYPE:
                return mindmap_retitled(text, title)  # son titre est la ligne « # Titre », comme dans Malorean Notes
            if keeps_title_in_text(meta) or meta.get(TYPE_PROPERTY) in HEADING_TITLE_TYPES:
                return with_heading_title(text, title)
            header, body = split_header(text)
            return with_title(header, title) + body

        return self._rewrite(workspace, page_id, expected_version, replace_title)

    def page_from_text(self, workspace: str, page_id: PageId, text: str) -> Page:
        path = self._page_file(workspace, page_id)
        meta, body = split_front_matter(text)
        title, body = split_title(meta, body, path.stem)
        blocks, chunks = parse_document(body, resolve_link=lambda href: resolve_href(page_id, href))
        return Page(page_id, title, blocks, _version(text.encode()), chunks, body, read_properties(meta))

    def write_file(self, workspace: str, page_id: PageId, text: str, expected_version: str) -> PageSource:
        return self._rewrite(workspace, page_id, expected_version, lambda _: text)

    def write_property(
        self, workspace: str, page_id: PageId, name: str, value: str | list[str] | None, expected_version: str
    ) -> PageSource:
        def replace_property(text: str) -> str:
            header, body = split_header(text)
            if value is None:
                return without_property(header, name) + body
            return (with_yaml_property(header, name, value) if isinstance(value, list) else with_property(header, name, value)) + body

        return self._rewrite(workspace, page_id, expected_version, replace_property)

    def create_page(
        self, workspace: str, page_id: PageId, title: str, markdown: str = "", properties: Mapping[str, str | list[str]] = {}
    ) -> None:
        """Crée le fichier de la page, avec son titre et son contenu, en une seule écriture."""
        if page_id.parent is None:
            raise InvalidWorkspace("un workspace n'a qu'une page principale")
        folder = self._folder_of(workspace, page_id.parent)
        name = page_id.segments[-1]
        with self._write_lock_of(workspace):
            if folder.is_dir() and any(entry.stem.lower() == name.lower() for entry in folder.iterdir()):
                raise AlreadyExists(name)
            folder.mkdir(parents=True, exist_ok=True)  # la première fiche d'un CRM crée aussi le dossier de ses fiches
            if properties.get(TYPE_PROPERTY) in HEADING_TITLE_TYPES:  # une fiche : son titre est le premier titre « # » du texte
                header = ""
                for key, value in properties.items():
                    header = with_yaml_property(header, key, value) if isinstance(value, list) else with_property(header, key, value)
                _write_atomically(folder / f"{name}{_EXTENSION}", new_page_text(header, title, markdown.strip("\n")))
                return
            _write_atomically(folder / f"{name}{_EXTENSION}", _new_page_text(title, markdown, properties))

    def discard_page(self, workspace: str, page_id: PageId) -> None:
        path = self._page_file(workspace, page_id)
        with self._write_lock_of(workspace):
            path.unlink()
            self._forget(path)
            folder = path.parent
            if not any(folder.iterdir()):
                folder.rmdir()

    def page_exists(self, workspace: str, page_id: PageId) -> bool:
        try:
            self._page_file(workspace, page_id)
        except (WorkspaceNotFound, PageNotFound, InvalidWorkspace):
            return self._fiche_folder_exists(workspace, page_id)
        return True

    def _fiche_folder_exists(self, workspace: str, page_id: PageId) -> bool:
        """Un dossier de fiches n'a pas de page : il « existe » quand son dossier est là."""
        try:
            return is_fiche_folder(page_id) and self._folder_of(workspace, page_id).is_dir()
        except (WorkspaceNotFound, PageNotFound, InvalidWorkspace):
            return False

    def list_children(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        folder = self._folder_of(workspace, page_id)
        if not folder.is_dir():
            return []
        children = [
            PageSummary(page_id.child(file.stem), self._title_of(file, page_id.child(file.stem)))
            for file in folder.iterdir()
            if _is_page_file(file) and self._is_inside_root(file)
        ]
        return sorted(children, key=lambda child: child.title.casefold())

    def has_children(self, workspace: str, page_id: PageId) -> bool:
        return self._has_pages(self._folder_of(workspace, page_id))

    def has_branches(self, workspace: str, page_id: PageId) -> bool:
        """Une sous-page a-t-elle elle-même des sous-pages ? Les dossiers seuls sont regardés, aucun fichier n'est lu."""
        folder = self._folder_of(workspace, page_id)
        try:
            with os.scandir(folder) as entries:
                subfolders = [Path(e.path) for e in entries if e.is_dir() and not e.name.startswith(".")]
        except (FileNotFoundError, NotADirectoryError):
            return False
        return any(
            (sub.parent / f"{sub.name}{_EXTENSION}").is_file() and self._is_inside_root(sub) and self._has_pages(sub)
            for sub in subfolders
        )

    def _has_pages(self, folder: Path) -> bool:
        try:
            with os.scandir(folder) as entries:
                return any(
                    entry.name.endswith(_EXTENSION) and not entry.name.startswith(".") and entry.is_file()
                    and (not entry.is_symlink() or self._is_inside_root(Path(entry.path)))
                    for entry in entries
                )
        except (FileNotFoundError, NotADirectoryError):
            return False


def _new_page_text(title: str, markdown: str, properties: Mapping[str, str]) -> str:
    """Le fichier d'une page neuve. Une carte mentale a son titre dans la ligne « # Titre » du corps, sans « title: »."""
    body = markdown.strip("\n")
    mindmap = properties.get(TYPE_PROPERTY) == MINDMAP_TYPE
    header = "" if mindmap else with_title("", title)
    for key, value in properties.items():
        header = with_property(header, key, value)
    if mindmap:
        return header + with_mindmap_heading(body + "\n" if body else "", title)
    return header + (body + "\n" if body else "")

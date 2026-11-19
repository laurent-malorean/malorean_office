"""Liens entre pages : écrire un lien, corriger ceux d'une IA, récrire ceux qui mènent à une page déplacée ou restaurée ailleurs,
retirer ceux qui mènent à une page supprimée pour de bon."""

from __future__ import annotations

from pathlib import Path

from wiki.application.ports import LinkFix
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.files import _EXTENSION, _write_atomically
from wiki.infrastructure.markdown_fs.markdown_parser import split_header
from wiki.infrastructure.markdown_fs.indexes import IndexFiles
from wiki.infrastructure.markdown_fs.page_links import fix_links, page_href, rebase_links, unlink


class LinkFiles(IndexFiles):
    def link_markdown(self, source: PageId, target: PageId, text: str) -> str:
        escaped = text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
        return f"[{escaped}]({page_href(source, target)})"

    def fix_links(self, workspace: str, source: PageId, markdown: str) -> LinkFix:
        return fix_links(markdown, source, lambda page: self.page_exists(workspace, page))

    def _rebase_links_to(self, workspace: str, original: PageId, moved: PageId) -> None:
        """Les autres pages du workspace : leurs liens vers la page déplacée (ou ses sous-pages, ses pièces
        jointes) sont récrits ; leur propre place ne change pas. Seules les pages qui en ont sont relues, trouvées
        d'après l'index des liens : leurs liens n'ont pas encore changé, ils mènent toujours à l'ancienne place ; et
        celles qui ont des liens Obsidian."""
        directory = self._workspace_dir(workspace)
        index = self._links(workspace)
        # Un lien Obsidian vers l'ancienne place ne la désigne plus : seul son texte dit s'il la concernait.
        for page_id in sorted({*index.citing(original), *index.obsidian_pages()}, key=str):
            if page_id == moved or moved in page_id.lineage:
                continue  # la page déplacée et ses sous-pages : déjà récrites
            file = directory.joinpath(*page_id.segments).with_suffix(_EXTENSION)
            if file.is_symlink():
                continue  # raccourci : on ne remplace pas ce qu'il désigne
            try:
                raw = file.read_text(encoding="utf-8")
                header, body = split_header(raw)
                rebased = rebase_links(body, page_id, page_id, (original, moved))
                if rebased != body:
                    _write_atomically(file, header + rebased)
                    self._forget(file)
            except (UnicodeDecodeError, OSError):
                continue

    def _unlink_from(self, workspace: str, original: PageId) -> None:
        """Les autres pages du workspace : leurs liens vers la page supprimée pour de bon (ou ses sous-pages) sont retirés,
        sauf vers une page qui existe de nouveau à cette place. Seules les pages qui en ont sont relues (l'index des liens)."""
        directory = self._workspace_dir(workspace)

        def gone(page: PageId) -> bool:
            return (page == original or original in page.lineage) and not self.page_exists(workspace, page)

        for page_id in self._links(workspace).citing(original):
            file = directory.joinpath(*page_id.segments).with_suffix(_EXTENSION)
            if file.is_symlink():
                continue  # raccourci : on ne remplace pas ce qu'il désigne
            try:
                header, body = split_header(file.read_text(encoding="utf-8"))
                kept = unlink(body, page_id, gone)
                if kept != body:
                    _write_atomically(file, header + kept)
                    self._forget(file)
            except (UnicodeDecodeError, OSError):
                continue

    def _rebase_links(self, path: Path, original: PageId, restored: PageId) -> None:
        """Une page restaurée ailleurs : ses liens, et ceux de ses enfants, sont récrits depuis leur nouvelle place.
        Une page qu'on ne peut pas récrire garde ses liens : la restauration, elle, est faite."""
        for parts, text in self._rebased(path, original, restored):
            try:
                _write_atomically(path.parent.joinpath(*parts), text)
            except OSError:
                continue  # la page est restaurée ; seuls ses liens restent à reprendre à la main

    def _rebased(self, path: Path, original: PageId, new: PageId) -> list[tuple[tuple[str, ...], str]]:
        """Les fichiers de la page (path, rangée en original) et de ses enfants dont les liens changent quand elle est
        rangée en new : leur chemin depuis le dossier de path, et leur nouveau texte. Les fichiers cachés (ou dans un
        dossier caché) et ceux qui ne sont pas en UTF-8 ne sont pas des pages : ignorés."""
        folder = path.with_suffix("")
        children = (child.relative_to(folder) for child in sorted(folder.rglob(f"*{_EXTENSION}")))
        pages = [((path.name,), path, new)] + [
            ((folder.name, *child.parts), folder / child, PageId(new.segments + child.with_suffix("").parts))
            for child in children
            if not any(part.startswith(".") for part in child.parts)
        ]
        rebased = []
        for parts, file, page_id in pages:
            if file.is_symlink() or not self._is_inside_root(file):
                continue  # raccourci : on ne lit ni ne remplace ce qu'il désigne, peut-être hors du wiki
            old_id = PageId(original.segments + page_id.segments[len(new.segments) :])
            try:
                header, body = split_header(file.read_text(encoding="utf-8"))
            except (UnicodeDecodeError, OSError):
                continue
            text = rebase_links(body, old_id, page_id, (original, new))
            if text != body:
                rebased.append((parts, header + text))
        return rebased

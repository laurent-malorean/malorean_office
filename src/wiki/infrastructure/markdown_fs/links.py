"""Liens entre pages : écrire un lien, corriger ceux d'une IA, récrire ceux qui mènent à une page déplacée ou restaurée ailleurs."""

from __future__ import annotations

from pathlib import Path

from wiki.application.ports import LinkFix
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.files import _EXTENSION, _write_atomically
from wiki.infrastructure.markdown_fs.markdown_parser import split_header
from wiki.infrastructure.markdown_fs.outlines import OutlineFiles
from wiki.infrastructure.markdown_fs.page_links import fix_links, page_href, rebase_links


class LinkFiles(OutlineFiles):
    def link_markdown(self, source: PageId, target: PageId, text: str) -> str:
        escaped = text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
        return f"[{escaped}]({page_href(source, target)})"

    def fix_links(self, workspace: str, source: PageId, markdown: str) -> LinkFix:
        return fix_links(markdown, source, lambda page: self.page_exists(workspace, page))

    def _rebase_links_to(self, workspace: str, original: PageId, moved: PageId) -> None:
        """Les autres pages du workspace : leurs liens vers la page déplacée (ou ses sous-pages, ses pièces
        jointes) sont récrits ; leur propre place ne change pas. Seules les pages qui en ont sont relues, trouvées
        d'après leur résumé."""
        directory = self._workspace_dir(workspace)
        folder = "/".join(original.segments)
        for outline in self.outline(workspace):
            page_id = outline.summary.id
            if page_id == moved or moved in page_id.lineage:
                continue  # la page déplacée et ses sous-pages : déjà récrites
            cites = any(target == original or original in target.lineage for target in outline.links) or any(
                file.startswith(f"{folder}/") for file in outline.files
            )
            if not cites:
                continue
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

    def _rebase_links(self, path: Path, original: PageId, restored: PageId) -> None:
        """Une page restaurée ailleurs : ses liens, et ceux de ses enfants, sont récrits depuis leur nouvelle place.
        Les fichiers cachés (ou dans un dossier caché) et ceux qui ne sont pas en UTF-8 ne sont pas des pages : ignorés.
        Une page qu'on ne peut pas récrire garde ses liens : la restauration, elle, est faite."""
        folder = path.with_suffix("")
        children = (child.relative_to(folder) for child in sorted(folder.rglob(f"*{_EXTENSION}")))
        pages = [(path, restored)] + [
            (folder / child, PageId(restored.segments + child.with_suffix("").parts))
            for child in children
            if not any(part.startswith(".") for part in child.parts)
        ]
        for file, page_id in pages:
            if file.is_symlink() or not self._is_inside_root(file):
                continue  # raccourci : on ne lit ni ne remplace ce qu'il désigne, peut-être hors du wiki
            old_id = PageId(original.segments + page_id.segments[len(restored.segments) :])
            try:
                raw = file.read_text(encoding="utf-8")
                header, body = split_header(raw)
                rebased = rebase_links(body, old_id, page_id, (original, restored))
                if rebased != body:
                    _write_atomically(file, header + rebased)
            except (UnicodeDecodeError, OSError):
                continue  # la page est restaurée ; seuls ses liens restent à reprendre à la main

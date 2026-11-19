"""Les résumés des pages (titre, liens, texte brut, pièces jointes) : toutes les pages d'un workspace en un parcours, gardés en
mémoire et d'un lancement à l'autre ; seules les pages modifiées entre-temps sont relues."""

from __future__ import annotations

import json
import os
from pathlib import Path

from wiki.application.ports import PageNotFound
from wiki.domain.model import InvalidPageId, PageId, PageOutline, PageSummary
from wiki.infrastructure.markdown_fs.files import WikiFiles, _EXTENSION, _OUTLINES_VERSION, _read_page
from wiki.infrastructure.watched_file import file_stamp


class OutlineFiles(WikiFiles):
    def outline(self, workspace: str) -> list[PageOutline]:
        """Un seul parcours des dossiers ; seul le résumé de chaque page est gardé en mémoire, pas son contenu."""
        directory = self._workspace_dir(workspace)
        main_page = self._load_workspace(directory).main_page
        outline: list[PageOutline] = []

        def visit(path: Path, page_id: PageId, stat: os.stat_result) -> None:
            outline.append(self._outline_of(path, page_id, stat))
            folder = path.with_suffix("")
            try:
                entries = sorted(os.scandir(folder), key=lambda entry: entry.name)
            except (FileNotFoundError, NotADirectoryError):
                return
            folder_is_link = folder.is_symlink()
            for entry in entries:
                child = Path(entry.path)
                # Un raccourci (fichier ou dossier) peut mener hors du wiki : vérifié ; le reste y est forcément.
                if (
                    entry.name.endswith(_EXTENSION)
                    and not entry.name.startswith(".")
                    and entry.is_file()
                    and (not (entry.is_symlink() or folder_is_link) or self._is_inside_root(child))
                ):
                    visit(child, page_id.child(child.stem), entry.stat())

        main_file = directory / f"{main_page.segments[0]}{_EXTENSION}"
        if not self._is_inside_root(main_file):
            raise PageNotFound(str(main_page))
        visit(main_file, main_page, main_file.stat())
        return outline

    def _outline_of(self, path: Path, page_id: PageId, stat: os.stat_result) -> PageOutline:
        stamp = file_stamp(stat)
        outline = self._outlines.get((path, page_id), stamp)
        if outline is None:
            page = self._pages.get((path, page_id), stamp) or _read_page(path, page_id)
            outline = page.outline
            self._outlines.put((path, page_id), stamp, outline)
        return outline

    def save_outlines(self) -> None:
        """Enregistre les résumés des pages pour le prochain lancement."""
        if self._outlines_file is None:
            return
        pages = [
            [path.relative_to(self._root).as_posix(), str(page_id), list(stamp), o.summary.title, [str(link) for link in o.links], o.text, list(o.files)]
            for (path, page_id), stamp, o in self._outlines.snapshot()
            if path.is_relative_to(self._root)
        ]
        temporary = self._outlines_file.with_name(f".{self._outlines_file.name}.tmp")
        temporary.write_text(json.dumps({"version": _OUTLINES_VERSION, "pages": pages}, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self._outlines_file)

    def _load_outlines(self) -> None:
        """Absent, illisible ou d'un autre format : les pages seront simplement relues."""
        try:
            saved = json.loads(self._outlines_file.read_text(encoding="utf-8")) if self._outlines_file else None
            if not isinstance(saved, dict) or saved.get("version") != _OUTLINES_VERSION:
                return
            loaded = [
                (
                    (self._root / path, PageId.parse(page_id)),
                    (int(stamp[0]), int(stamp[1]), int(stamp[2])),
                    PageOutline(
                        PageSummary(PageId.parse(page_id), str(title)), tuple(PageId.parse(link) for link in links), str(text),
                        tuple(str(file) for file in files),
                    ),
                )
                for path, page_id, stamp, title, links, text, files in saved["pages"]
            ]
        except (OSError, ValueError, TypeError, KeyError, InvalidPageId):
            return
        for key, stamp, outline in loaded:
            self._outlines.put(key, stamp, outline)

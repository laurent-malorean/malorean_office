"""Déplacer une page sous une autre, avec ses sous-pages et ses pièces jointes ; les liens qui la concernent suivent."""

from __future__ import annotations

import os

from wiki.application.ports import AlreadyExists
from wiki.domain.model import PageId, check_move
from wiki.infrastructure.markdown_fs.files import _EXTENSION
from wiki.infrastructure.markdown_fs.links import LinkFiles


class MoveFiles(LinkFiles):
    def move_page(self, workspace: str, page_id: PageId, new_parent: PageId) -> PageId:
        """Range la page (avec ses sous-pages et ses pièces jointes) sous new_parent, et récrit les liens du
        workspace qui la concernent pour qu'ils mènent toujours aux mêmes pages et aux mêmes fichiers."""
        check_move(page_id, new_parent)
        with self._write_lock:
            source = self._page_file(workspace, page_id)
            parent_file = self._page_file(workspace, new_parent)
            if page_id.parent == new_parent:
                return page_id
            name = page_id.segments[-1]
            folder = parent_file.with_suffix("")
            if folder.is_dir() and any(
                entry.name.lower() in (name.lower(), f"{name}{_EXTENSION}".lower()) for entry in folder.iterdir()
            ):
                raise AlreadyExists(name)
            folder.mkdir(exist_ok=True)
            moves = [(source, folder / source.name), (source.with_suffix(""), folder / name)]
            for origin, destination in moves:
                if origin.exists():
                    os.replace(origin, destination)
            if not any(source.parent.iterdir()):
                source.parent.rmdir()
            self._forget(source)
            moved = new_parent.child(name)
            self._rebase_links(folder / source.name, page_id, moved)
            self._rebase_links_to(workspace, page_id, moved)
        return moved

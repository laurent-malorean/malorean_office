"""Déplacer une page sous une autre, avec ses sous-pages et ses pièces jointes ; les liens qui la concernent suivent.

Un déplacement écrit plusieurs fichiers. Il est d'abord noté, avec les nouveaux textes de la page et de ses sous-pages,
dans le journal du workspace (<workspace>/.operation-en-cours.json, hors du wiki et de son historique), effacé une fois
le déplacement fini : un déplacement interrompu (arrêt du wiki) est terminé au lancement suivant (prepare). Chaque étape
peut être refaite sans dommage : déplacer ce qui ne l'est pas encore, écrire les textes notés, récrire les liens des
autres pages qui mènent encore à l'ancienne place."""

from __future__ import annotations

import json
import os

from wiki.application.ports import AlreadyExists
from wiki.domain.model import PageId, check_move
from wiki.infrastructure.markdown_fs.files import _EXTENSION, _write_atomically
from wiki.infrastructure.markdown_fs.links import LinkFiles

_JOURNAL = ".operation-en-cours.json"


class MoveFiles(LinkFiles):
    def move_page(self, workspace: str, page_id: PageId, new_parent: PageId) -> PageId:
        """Range la page (avec ses sous-pages et ses pièces jointes) sous new_parent, et récrit les liens du
        workspace qui la concernent pour qu'ils mènent toujours aux mêmes pages et aux mêmes fichiers."""
        check_move(page_id, new_parent)
        with self._write_lock_of(workspace):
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
            moved = new_parent.child(name)
            texts = {"/".join(parts): text for parts, text in self._rebased(source, page_id, moved)}
            journal = {"page": str(page_id), "sous": str(new_parent), "textes": texts}
            _write_atomically(self._journal(workspace), json.dumps(journal, ensure_ascii=False))
            self._finish_move(workspace, journal)
        return moved

    def prepare(self, workspace: str) -> None:
        with self._write_lock_of(workspace):
            journal = self._journal(workspace)
            if journal.is_file():
                self._finish_move(workspace, json.loads(journal.read_text(encoding="utf-8")))
        super().prepare(workspace)

    def _journal(self, workspace: str):
        return self._workspace_dir(workspace).parent / _JOURNAL

    def _finish_move(self, workspace: str, journal: dict) -> None:
        page_id, new_parent = PageId.parse(journal["page"]), PageId.parse(journal["sous"])
        directory = self._workspace_dir(workspace)
        source = directory.joinpath(*page_id.segments).with_suffix(_EXTENSION)
        folder = directory.joinpath(*new_parent.segments)
        name = page_id.segments[-1]
        folder.mkdir(exist_ok=True)
        for origin, destination in ((source, folder / source.name), (source.with_suffix(""), folder / name)):
            if origin.exists():
                os.replace(origin, destination)
        if source.parent.is_dir() and not any(source.parent.iterdir()):
            source.parent.rmdir()
        self._forget(source)
        for path, text in journal["textes"].items():
            file = folder.joinpath(*path.split("/"))
            _write_atomically(file, text)
            self._forget(file)
        self._rebase_links_to(workspace, page_id, new_parent.child(name))
        self._journal(workspace).unlink()

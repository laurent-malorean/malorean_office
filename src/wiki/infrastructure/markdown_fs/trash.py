"""La corbeille d'un workspace : une page et ses enfants y passent, en ressortent (à leur place ou ailleurs), ou sont
supprimés pour de bon."""

from __future__ import annotations

import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from wiki.application.ports import AlreadyExists, PageNotFound, TrashEntryNotFound
from wiki.domain.model import PageId, TrashEntry
from wiki.infrastructure.markdown_fs.files import _EXTENSION, _TRASH, _TRASH_META
from wiki.infrastructure.markdown_fs.links import LinkFiles
from wiki.infrastructure.markdown_fs.title_line import title_of_file


class TrashFiles(LinkFiles):
    def trash_page(self, workspace: str, page_id: PageId) -> TrashEntry:
        path = self._page_file(workspace, page_id)
        folder = path.with_suffix("")
        with self._write_lock_of(workspace):
            try:
                title = _read_title(path)
            except FileNotFoundError:  # déjà supprimée par une requête simultanée
                raise PageNotFound(str(page_id)) from None
            deleted_at = datetime.now(UTC)
            entry_id = f"{deleted_at:%Y%m%dT%H%M%S%f}-{page_id.segments[-1]}"
            entry_dir = self._workspace_dir(workspace) / _TRASH / entry_id
            entry_dir.mkdir(parents=True)
            try:
                os.replace(path, entry_dir / path.name)
                if folder.is_dir():
                    os.replace(folder, entry_dir / folder.name)
                # En dernier : une entrée n'existe dans la corbeille qu'avec sa fiche.
                (entry_dir / _TRASH_META).write_text(
                    json.dumps({"original": str(page_id), "title": title, "deleted_at": deleted_at.isoformat()}),
                    encoding="utf-8",
                )
            except BaseException:
                # Échec en cours de route : tout revient à sa place, rien ne reste dans la corbeille.
                for moved, origin in ((entry_dir / path.name, path), (entry_dir / folder.name, folder)):
                    if moved.exists():
                        os.replace(moved, origin)
                shutil.rmtree(entry_dir, ignore_errors=True)
                raise
            if not any(path.parent.iterdir()):  # dossier des enfants devenu vide
                path.parent.rmdir()
            self._forget(path)
        return self._trash_entry(entry_dir)

    def list_trash(self, workspace: str) -> list[TrashEntry]:
        trash = self._workspace_dir(workspace) / _TRASH
        if not trash.is_dir():
            return []
        entries = [self._trash_entry(d) for d in trash.iterdir() if (d / _TRASH_META).is_file()]
        return sorted(entries, key=lambda e: e.id, reverse=True)

    def purge_trash(self, workspace: str, entry_id: str) -> None:
        """Supprime pour de bon une entrée de la corbeille : la page, ses enfants et leurs pièces jointes ; les liens vers
        elles sont retirés des autres pages."""
        entry_dir = self._entry_dir(workspace, entry_id)
        with self._write_lock_of(workspace):
            if not (entry_dir / _TRASH_META).is_file():
                raise TrashEntryNotFound(entry_id)
            original = self._trash_entry(entry_dir).original
            shutil.rmtree(entry_dir)
            self._unlink_from(workspace, original)

    def restore_page(self, workspace: str, entry_id: str, parent_id: PageId) -> PageId:
        entry_dir = self._entry_dir(workspace, entry_id)
        with self._write_lock_of(workspace):
            try:
                original = self._trash_entry(entry_dir).original
            except (FileNotFoundError, NotADirectoryError):  # absente, ou déjà restaurée par une requête simultanée
                raise TrashEntryNotFound(entry_id) from None
            # Sous le verrou : la page parente peut avoir été supprimée entre-temps.
            folder = self._folder_of(workspace, parent_id)
            name = original.segments[-1]
            _check_name_is_free(folder, name)
            folder.mkdir(exist_ok=True)
            _move_back(entry_dir, folder, name)
            # Ce qui reste (fichiers ajoutés par le système, comme .DS_Store) n'empêche pas la restauration.
            shutil.rmtree(entry_dir, ignore_errors=True)
            restored = parent_id.child(name)
            if restored != original:
                self._rebase_links(folder / f"{name}{_EXTENSION}", original, restored)
        return restored

    def _entry_dir(self, workspace: str, entry_id: str) -> Path:
        if not entry_id or entry_id.startswith(".") or "/" in entry_id:
            raise TrashEntryNotFound(entry_id)
        return self._workspace_dir(workspace) / _TRASH / entry_id

    def _trash_entry(self, entry_dir: Path) -> TrashEntry:
        meta = json.loads((entry_dir / _TRASH_META).read_text(encoding="utf-8"))
        pages = sum(1 for f in entry_dir.rglob(f"*{_EXTENSION}") if not f.name.startswith("."))
        return TrashEntry(entry_dir.name, PageId.parse(meta["original"]), meta["title"], meta["deleted_at"], pages)


def _read_title(path: Path) -> str:
    """Le titre d'une page, lu dans son fichier."""
    return title_of_file(path.read_text(encoding="utf-8"), path.stem)


def _check_name_is_free(folder: Path, name: str) -> None:
    """AlreadyExists si une page ou un dossier de ce nom (sans tenir compte de la casse) est déjà dans folder."""
    if folder.is_dir() and any(
        entry.name.lower() in (name.lower(), f"{name}{_EXTENSION}".lower()) for entry in folder.iterdir()
    ):
        raise AlreadyExists(name)


def _move_back(entry_dir: Path, folder: Path, name: str) -> None:
    """Remet la page et son dossier d'enfants dans folder, puis retire la marque de la corbeille."""
    page_file = f"{name}{_EXTENSION}"
    moves = [(entry_dir / page_file, folder / page_file), (entry_dir / name, folder / name)]
    try:
        for source, destination in moves:
            if source.exists():
                os.replace(source, destination)
        (entry_dir / _TRASH_META).unlink()
    except BaseException:
        # Échec en cours de route : l'entrée reste entière dans la corbeille, restaurable plus tard.
        for source, destination in moves:
            if destination.exists() and not source.exists():
                os.replace(destination, source)
        if not any(folder.iterdir()):
            folder.rmdir()
        raise

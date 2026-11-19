"""Pièces jointes : rangées dans le dossier de la page, comme ses pages enfants."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import BinaryIO

from wiki.application.ports import AttachmentNotFound, AttachmentTooLarge, InvalidWorkspace, WorkspaceNotFound
from wiki.domain.model import PageId, is_image
from wiki.infrastructure.markdown_fs.files import WikiFiles, _EXTENSION
from wiki.infrastructure.markdown_fs.page_links import file_href


def _free_name(folder: Path, name: str) -> str:
    """Le nom, ou, s'il est pris (sans tenir compte des majuscules), « nom 1.ext », « nom 2.ext »… comme Obsidian."""
    taken = {entry.name.lower() for entry in folder.iterdir()}
    stem, dot, extension = name.rpartition(".") if "." in name.lstrip(".") else (name, "", "")
    candidate, n = name, 0
    while candidate.lower() in taken:
        n += 1
        candidate = f"{stem} {n}{dot}{extension}"
    return candidate


class AttachmentFiles(WikiFiles):
    def save_attachment(self, workspace: str, page_id: PageId, name: str, content: BinaryIO, max_bytes: int) -> str:
        directory = self._workspace_dir(workspace)
        folder = self._page_file(workspace, page_id).with_suffix("")
        created = not folder.exists()
        folder.mkdir(exist_ok=True)
        temporary = folder / f".{secrets.token_hex(8)}.envoi"
        try:
            size = 0
            with temporary.open("wb") as out:
                while chunk := content.read(1 << 20):  # au fil de l'envoi : un gros fichier ne charge pas la mémoire
                    size += len(chunk)
                    if size > max_bytes:
                        raise AttachmentTooLarge(name)
                    out.write(chunk)
            with self._write_lock_of(workspace):
                final = folder / _free_name(folder, name)
                os.replace(temporary, final)
        except BaseException:
            temporary.unlink(missing_ok=True)
            if created and not any(folder.iterdir()):
                folder.rmdir()
            raise
        return final.relative_to(directory).as_posix()

    def attachment_file(self, workspace: str, path: str) -> Path:
        """Le fichier joint désigné par son chemin dans le workspace ; AttachmentNotFound sinon
        (pages, fichiers cachés et chemins hors du workspace exclus)."""
        directory = self._workspace_dir(workspace)
        parts = path.split("/")
        if not path or any(part in ("", ".", "..") or part.startswith(".") for part in parts):
            raise AttachmentNotFound(path)
        file = directory.joinpath(*parts)
        if file.suffix.lower() == _EXTENSION or not file.is_file() or not file.resolve().is_relative_to(directory.resolve()):
            raise AttachmentNotFound(path)
        return file

    def attachment_exists(self, workspace: str, path: str) -> bool:
        try:
            self.attachment_file(workspace, path)
        except (AttachmentNotFound, WorkspaceNotFound, InvalidWorkspace):
            return False
        return True

    def discard_attachment(self, workspace: str, path: str) -> None:
        file = self.attachment_file(workspace, path)
        with self._write_lock_of(workspace):
            file.unlink()
            if not any(file.parent.iterdir()):
                file.parent.rmdir()

    def attachment_markdown(self, source: PageId, path: str, text: str) -> str:
        escaped = text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
        # Une image s'écrit « ![…](…) » : Obsidian l'affiche aussi dans la page.
        return f"{'!' if is_image(path) else ''}[{escaped}]({file_href(source, path)})"

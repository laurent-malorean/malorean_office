"""Les noms des pages et des pièces jointes d'un workspace, pour trouver ce que désigne un lien Obsidian.

Gardés en mémoire tant qu'aucun dossier du wiki n'a changé : créer, renommer, déplacer ou supprimer un fichier change
la date de modification de son dossier, et seule cette date est relue (un dossier pour environ 50 pages). Le texte des
pages n'est jamais lu. generation change à chaque fois que les noms changent : ce qui en a été tiré est alors à refaire.
Les fichiers cachés, la corbeille et les raccourcis ne sont pas des pages ni des pièces jointes : ignorés."""

from __future__ import annotations

import os
import threading
from pathlib import Path

from wiki.domain.obsidian_links import Path as WikiPath

_EXTENSION = ".md"


class FileNames:
    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._lock = threading.Lock()
        self._folders: dict[str, int] = {}  # dossier → date de modification, à la dernière lecture
        self._pages: dict[str, list[WikiPath]] = {}  # nom de page sans majuscules → chemins
        self._files: dict[str, list[WikiPath]] = {}  # nom de fichier sans majuscules → chemins
        self.generation = 0

    def refresh(self) -> int:
        """Relit les noms si un dossier a changé ; rend la génération à jour."""
        with self._lock:
            if not self._folders or self._changed():
                self._read()
                self.generation += 1
            return self.generation

    def pages_named(self, name: str) -> list[WikiPath]:
        return self._pages.get(name.casefold(), [])

    def files_named(self, name: str) -> list[WikiPath]:
        return self._files.get(name.casefold(), [])

    def _changed(self) -> bool:
        for folder, modified in self._folders.items():
            try:
                if os.stat(folder).st_mtime_ns != modified:
                    return True
            except OSError:
                return True
        return False

    def _read(self) -> None:
        folders: dict[str, int] = {}
        pages: dict[str, list[WikiPath]] = {}
        files: dict[str, list[WikiPath]] = {}

        def walk(folder: Path, parts: WikiPath) -> None:
            try:
                folders[str(folder)] = os.stat(folder).st_mtime_ns
                entries = sorted(os.scandir(folder), key=lambda entry: entry.name)
            except OSError:
                return
            for entry in entries:
                if entry.name.startswith(".") or entry.is_symlink():
                    continue
                if entry.is_dir():
                    walk(Path(entry.path), (*parts, entry.name))
                elif entry.name.endswith(_EXTENSION):
                    stem = entry.name.removesuffix(_EXTENSION)
                    pages.setdefault(stem.casefold(), []).append((*parts, stem))
                else:
                    files.setdefault(entry.name.casefold(), []).append((*parts, entry.name))

        walk(self._directory, ())
        self._folders, self._pages, self._files = folders, pages, files

"""Un fichier consulté à chaque requête, relu seulement quand il a changé (date, taille ou inode).

Les fichiers sont réécrits par substitution (os.replace) : chaque écriture, y compris par un autre
processus comme « wiki-compte », change l'inode et donc la lecture suivante.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Generic, TypeVar

T = TypeVar("T")


class WatchedFile(Generic[T]):
    def __init__(self, path: Path, parse: Callable[[str], T], empty: Callable[[], T]) -> None:
        self._path = path
        self._parse = parse
        self._empty = empty
        self._cached: tuple[tuple[int, int, int], T] | None = None

    def read(self) -> T:
        """Le contenu analysé ; ne pas le modifier (il est partagé entre les appels)."""
        try:
            stat = self._path.stat()
        except FileNotFoundError:
            return self._empty()
        stamp = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
        cached = self._cached
        if cached is not None and cached[0] == stamp:
            return cached[1]
        value = self._parse(self._path.read_text(encoding="utf-8"))
        self._cached = (stamp, value)
        return value

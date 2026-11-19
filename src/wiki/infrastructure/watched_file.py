"""Un fichier consulté à chaque requête, relu seulement quand il a changé (date, taille ou inode).

Date, taille et inode peuvent rester les mêmes entre deux écritures rapprochées (date à la seconde sur
certains systèmes de fichiers, inode réutilisé) : comme git, un fichier modifié depuis moins de
SETTLE_SECONDS est relu à chaque fois. Au-delà, toute nouvelle écriture change forcément sa date.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Generic, TypeVar

T = TypeVar("T")

SETTLE_SECONDS = 2.0  # précision de date la plus grossière (FAT)


def file_stamp(stat: os.stat_result) -> tuple[int, int, int] | None:
    """L'empreinte d'un fichier pour savoir s'il a changé ; None s'il vient de changer (à relire à chaque fois)."""
    if time.time() - stat.st_mtime < SETTLE_SECONDS:
        return None
    return (stat.st_mtime_ns, stat.st_size, stat.st_ino)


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
        stamp = file_stamp(stat)
        cached = self._cached
        if stamp is not None and cached is not None and cached[0] == stamp:
            return cached[1]
        value = self._parse(self._path.read_text(encoding="utf-8"))
        self._cached = None if stamp is None else (stamp, value)
        return value

"""La page la plus proche : ce que désigne un nom dans un lien Obsidian (voir docs/ontology.md)."""

from __future__ import annotations

from collections.abc import Iterable

from wiki.domain.model import PageId

Path = tuple[str, ...]  # le chemin d'une page (ses segments) ou d'une pièce jointe, depuis la racine du workspace


def closest(source: PageId, wanted: Path, candidates: Iterable[Path]) -> Path | None:
    """Parmi les candidats dont le chemin finit par wanted (sans tenir compte des majuscules), celui rangé sous la page
    source, sinon à côté d'elle, sinon à côté d'une page parente, de la plus proche à la page principale ; sinon le
    chemin le plus court, puis le premier par ordre alphabétique. None : aucun candidat de ce nom."""
    tail = tuple(part.casefold() for part in wanted)
    found = [path for path in candidates if tuple(part.casefold() for part in path[-len(tail) :]) == tail]
    return min(found, key=lambda path: _distance(source, path), default=None)


def _distance(source: PageId, path: Path) -> tuple:
    folder = path[:-1]
    if source.segments[: len(folder)] == folder:
        return (0, len(source.segments) - len(folder))
    return (1, len(path), "/".join(path))

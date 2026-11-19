"""Changements de pages sur le disque, signalés par le système (inotify sous Linux) : rien n'est relu
en boucle. Seuls les fichiers de pages (.md) visibles du dossier wiki/ d'un workspace comptent ; la corbeille,
les fichiers cachés ou temporaires, les pièces jointes et les autres outils du workspace sont ignorés."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from watchfiles import awatch

from wiki.application.ports import PageChange
from wiki.domain.model import InvalidPageId, PageId

_EXTENSION = ".md"
_WIKI = "wiki"


class FilePageChanges:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    async def changes(self) -> AsyncIterator[PageChange]:
        async for batch in awatch(self._root, debounce=200, step=50, recursive=True):
            seen: list[PageChange] = []
            for _, raw in sorted(batch, key=lambda item: item[1]):
                change = self._page_change(Path(raw))
                if change is not None and change not in seen:
                    seen.append(change)
            for change in seen:
                yield change

    def _page_change(self, path: Path) -> PageChange | None:
        try:
            parts = path.resolve().relative_to(self._root).parts
        except ValueError:
            return None
        # <workspace>/wiki/<page>.md, ou plus profond
        if len(parts) < 3 or parts[1] != _WIKI or not parts[-1].endswith(_EXTENSION) or any(p.startswith(".") for p in parts):
            return None
        try:
            return PageChange(parts[0], PageId(tuple([*parts[2:-1], parts[-1].removesuffix(_EXTENSION)])))
        except InvalidPageId:
            return None

"""Quand enregistrer une version, et au nom de qui.

Une version est enregistrée quand les pages d'un workspace sont restées calmes un instant (calm secondes) :
une série de modifications rapprochées (une saisie bloc par bloc) fait une seule version. Elle est signée par
qui a modifié par le wiki (session ou clé d'API) dans les dernières secondes ; sinon « hors du wiki »
(Obsidian, modification à la main).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

from wiki.application.ports import History, PageChange, PageSource, Version, VersionNotFound, WorkspaceRepository
from wiki.domain.model import Page, PageId

OUTSIDE_THE_WIKI = "hors du wiki"
_LISTED_PAGES = 5


class Authors:
    """Qui vient de modifier quel workspace par le wiki."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, memory: float = 60) -> None:
        self._clock = clock
        self._memory = memory
        self._latest: dict[str, tuple[str, float]] = {}

    def note(self, workspace: str, author: str) -> None:
        self._latest[workspace] = (author, self._clock())

    def take(self, workspace: str) -> str:
        author, when = self._latest.pop(workspace, (OUTSIDE_THE_WIKI, 0.0))
        return author if self._clock() - when <= self._memory else OUTSIDE_THE_WIKI


class VersionRecorder:
    def __init__(self, history: History, authors: Authors, calm: float = 3.0) -> None:
        self._history = history
        self._authors = authors
        self._calm = calm
        self._pending: dict[str, list[PageId]] = {}
        self._timers: dict[str, asyncio.Task[None]] = {}

    async def run(self, changes: asyncio.Queue[PageChange]) -> None:
        try:
            while True:
                change = await changes.get()
                pages = self._pending.setdefault(change.workspace, [])
                if change.page not in pages:
                    pages.append(change.page)
                if timer := self._timers.get(change.workspace):
                    timer.cancel()
                self._timers[change.workspace] = asyncio.create_task(self._record_later(change.workspace))
        finally:
            for timer in self._timers.values():
                timer.cancel()

    async def _record_later(self, workspace: str) -> None:
        await asyncio.sleep(self._calm)
        pages = self._pending.pop(workspace, [])
        self._timers.pop(workspace, None)
        if pages:
            author = self._authors.take(workspace)
            await asyncio.to_thread(self._history.record, workspace, author, _message([str(p) for p in pages]), pages)


def _message(pages: list[str]) -> str:
    if len(pages) > _LISTED_PAGES:
        return f"Modifié : {len(pages)} pages ({', '.join(pages[:_LISTED_PAGES])}…)"
    return f"Modifié : {', '.join(pages)}"


# --- Consulter et restaurer ---


class PageHistory:
    """Les versions d'une page, la plus récente d'abord."""

    def __init__(self, repository: WorkspaceRepository, history: History) -> None:
        self._repository = repository
        self._history = history

    def __call__(self, workspace: str, page_id: PageId) -> list[Version]:
        self._repository.get_page(workspace, page_id)  # page inconnue : PageNotFound
        return self._history.versions(workspace, page_id)


class OpenVersion:
    """Une ancienne version d'une page, à afficher (sans la modifier)."""

    def __init__(self, repository: WorkspaceRepository, history: History) -> None:
        self._repository = repository
        self._history = history

    def __call__(self, workspace: str, page_id: PageId, version_id: str) -> Page:
        return self._repository.page_from_text(workspace, page_id, _text_at(self._history, workspace, page_id, version_id))


class RestoreVersion:
    """Remet la page (titre, propriétés et contenu) telle qu'elle était : c'est une nouvelle version, on ne
    perd rien. Refusé si la page a changé depuis qu'on l'a affichée."""

    def __init__(self, repository: WorkspaceRepository, history: History) -> None:
        self._repository = repository
        self._history = history

    def __call__(self, workspace: str, page_id: PageId, version_id: str, current_version: str) -> PageSource:
        text = _text_at(self._history, workspace, page_id, version_id)
        return self._repository.write_file(workspace, page_id, text, current_version)


def _text_at(history: History, workspace: str, page_id: PageId, version_id: str) -> str:
    try:
        return history.page_at(workspace, page_id, version_id)
    except LookupError:
        raise VersionNotFound(version_id) from None

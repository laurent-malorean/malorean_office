"""Quand enregistrer une version, et au nom de qui.

Chaque écriture faite par le wiki le signale elle-même, avec son auteur (RecordedWrites : la personne connectée ou
« clé <nom> », pris dans current_author) ; le surveillant de fichiers ne compte que pour les changements faits hors du
wiki (Obsidian, à la main), signés « hors du wiki ». Une version est enregistrée quand les pages d'un workspace sont
restées calmes un instant (calm secondes) : une série de modifications rapprochées (une saisie bloc par bloc) fait une
seule version ; deux personnes qui écrivent en même temps ont chacune la leur.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any

from wiki.application.ports import History, PageChange, PageSource, Version, VersionNotFound, WorkspaceRepository
from wiki.domain.model import Page, PageId

OUTSIDE_THE_WIKI = "hors du wiki"
BY_THE_WIKI = "wiki"  # une écriture faite hors d'une requête (aucun auteur connu)
_LISTED_PAGES = 5

# Qui fait la requête en cours (posé par l'API) : l'auteur des écritures qu'elle fait.
current_author: ContextVar[str | None] = ContextVar("current_author", default=None)


# --- Les écritures du wiki, signalées ---

# Les écritures et la page qu'elles touchent : la position de l'identifiant de page dans leurs arguments, ou None
# (plusieurs pages : sous-pages, liens d'autres pages, corbeille).
_WRITES: dict[str, int | None] = {
    "write_source": 1, "write_blocks": 1, "write_file": 1, "write_property": 1, "write_title": 1, "write_typed": 1,
    "create_page": 1, "discard_page": 1, "save_attachment": 1,
    "discard_attachment": None, "move_page": None, "trash_page": None, "restore_page": None, "purge_trash": None,
}


class RecordedWrites:
    """Le dépôt, dont chaque écriture réussie est signalée : report(workspace, page ou None, auteur)."""

    def __init__(self, repository: WorkspaceRepository, report: Callable[[str, PageId | None, str], None]) -> None:
        self._repository = repository
        self._report = report

    def __getattr__(self, name: str) -> Any:
        method = getattr(self._repository, name)
        if name == "create_workspace":
            return self._recorded(method, lambda args: (args[0], None))
        if name not in _WRITES:
            return method
        position = _WRITES[name]
        return self._recorded(method, lambda args: (args[0], args[position] if position is not None else None))

    def _recorded(self, method: Callable[..., Any], target: Callable[[tuple], tuple[str, PageId | None]]) -> Callable[..., Any]:
        def write(*args: Any, **kwargs: Any) -> Any:
            result = method(*args, **kwargs)
            workspace, page = target(args)
            self._report(workspace, page, current_author.get() or BY_THE_WIKI)
            return result

        return write


# --- Enregistrer les versions ---


class VersionRecorder:
    def __init__(self, history: History, calm: float = 3.0) -> None:
        self._history = history
        self._calm = calm
        # Par (workspace, auteur) : les pages modifiées en attente d'une version (None : tout le workspace).
        self._pending: dict[tuple[str, str], list[PageId] | None] = {}
        self._timers: dict[tuple[str, str], asyncio.Task[None]] = {}

    async def run(self, changes: asyncio.Queue[PageChange]) -> None:
        try:
            while True:
                self._take(await changes.get())
        finally:
            for timer in self._timers.values():
                timer.cancel()

    def _take(self, change: PageChange) -> None:
        if change.author is None and self._written_by_the_wiki(change):
            return  # déjà signalée par le wiki, avec son auteur : le surveillant la voit ensuite
        key = (change.workspace, change.author or OUTSIDE_THE_WIKI)
        pages = self._pending.setdefault(key, [])
        if change.page is None:
            self._pending[key] = None
        elif pages is not None and change.page not in pages:
            pages.append(change.page)
        if timer := self._timers.get(key):
            timer.cancel()
        self._timers[key] = asyncio.create_task(self._record_later(key))

    def _written_by_the_wiki(self, change: PageChange) -> bool:
        return any(
            workspace == change.workspace and author != OUTSIDE_THE_WIKI and (pages is None or change.page in pages)
            for (workspace, author), pages in self._pending.items()
        )

    async def _record_later(self, key: tuple[str, str]) -> None:
        await asyncio.sleep(self._calm)
        pages = self._pending.pop(key, [])
        self._timers.pop(key, None)
        workspace, author = key
        message = "Modifié : plusieurs pages" if pages is None else _message([str(p) for p in pages])
        await asyncio.to_thread(self._history.record, workspace, author, message, pages)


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

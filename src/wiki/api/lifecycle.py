"""La vie de l'application : au lancement, la lecture d'avance des index, l'enregistrement des versions et la mise à
jour en direct ; à l'arrêt, les index sont enregistrés."""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from fastapi import FastAPI
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from wiki.api.events import ChangeHub
from wiki.application.crm import FinishIntents
from wiki.application.history import VersionRecorder
from wiki.application.ports import History, PageChange, PageChanges, WorkspaceRepository


class Lifecycle:
    def __init__(
        self, hub: ChangeHub, page_changes: PageChanges | None, history: History | None, history_calm: float
    ) -> None:
        self._hub = hub
        self._page_changes = page_changes
        self._history = history
        self._history_calm = history_calm
        # Chaque écriture faite par le wiki est signalée, avec son auteur, à l'enregistrement des versions (une fois lancé).
        self._recording: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[PageChange]]] = []

    def report_write(self, workspace: str, page, author: str) -> None:
        for loop, queue in self._recording:
            loop.call_soon_threadsafe(queue.put_nowait, PageChange(workspace, page, author))

    def lifespan(
        self, repository: WorkspaceRepository, mcp_sessions: StreamableHTTPSessionManager
    ) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
        @asynccontextmanager
        async def run(_: FastAPI) -> AsyncIterator[None]:
            # À part, et sans retenir l'arrêt du wiki : sur un petit serveur, la lecture peut durer.
            threading.Thread(target=_read_ahead, args=(repository,), name="lecture-d-avance", daemon=True).start()
            tasks = []
            with self._hub.listen() as changes_to_record:
                if self._history is not None:
                    self._recording.append((asyncio.get_running_loop(), changes_to_record))
                    recorder = VersionRecorder(self._history, self._history_calm)
                    tasks.append(asyncio.create_task(recorder.run(changes_to_record)))
                if self._page_changes is not None:
                    tasks.append(asyncio.create_task(self._hub.run(self._page_changes)))
                try:
                    async with mcp_sessions.run():
                        yield
                finally:
                    self._recording.clear()
                    for task in tasks:
                        task.cancel()
                    _save_indexes(repository)

        return run


def _read_ahead(repository: WorkspaceRepository) -> None:
    """Les index (liens, texte) de chaque workspace, lus d'avance : le premier affichage n'attend pas cette lecture."""
    for workspace in repository.list_workspaces():
        try:
            repository.prepare(workspace.name)
            FinishIntents(repository)(workspace.name)  # un geste du CRM interrompu par un arrêt du wiki
        except Exception:  # une page illisible : elle le sera aussi au premier affichage, qui le dira
            logging.getLogger("wiki").exception("lecture d'avance du workspace %s en échec", workspace.name)
    _save_indexes(repository)


def _save_indexes(repository: WorkspaceRepository) -> None:
    try:
        repository.save_indexes()
    except OSError:  # disque plein, droits… : le prochain lancement relira les pages, rien de plus
        logging.getLogger("wiki").exception("index des pages non enregistrés")

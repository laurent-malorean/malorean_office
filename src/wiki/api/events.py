"""Prévenir les navigateurs ouverts quand une page change (« server-sent events »).

Un seul fil lit les changements de pages et les distribue à chaque navigateur connecté. Une connexion
qui attend ne coûte presque rien ; le navigateur ne la garde ouverte que quand son onglet est visible.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager

from fastapi import Request

from wiki.application.ports import PageChange, PageChanges

# Un commentaire de temps en temps garde la connexion ouverte à travers les relais (tunnel).
KEEP_ALIVE_SECONDS = 25


class ChangeHub:
    def __init__(self) -> None:
        self._listeners: set[asyncio.Queue[PageChange]] = set()

    async def run(self, feed: PageChanges) -> None:
        async for change in feed.changes():
            for listener in list(self._listeners):
                listener.put_nowait(change)

    @contextmanager
    def listen(self) -> Iterator[asyncio.Queue[PageChange]]:
        listener: asyncio.Queue[PageChange] = asyncio.Queue()
        self._listeners.add(listener)
        try:
            yield listener
        finally:
            self._listeners.discard(listener)


async def page_events(hub: ChangeHub, workspace: str, request: Request) -> AsyncIterator[str]:
    with hub.listen() as listener:
        yield "retry: 3000\n\n"  # connexion perdue : le navigateur réessaie au bout de 3 s
        while not await request.is_disconnected():
            try:
                change = await asyncio.wait_for(listener.get(), timeout=KEEP_ALIVE_SECONDS)
            except TimeoutError:
                yield ": toujours là\n\n"
                continue
            if change.workspace == workspace:
                yield f"event: page\ndata: {json.dumps({'page': str(change.page)})}\n\n"

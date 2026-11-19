"""Le navigateur est prévenu quand une page de son workspace change (connexion « server-sent events »)."""

import asyncio
import http.client
import json
import queue
import socket
import threading
import time

import pytest
import uvicorn

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import PageChange
from wiki.domain.model import PageId


class Changes:
    """Changements poussés par le test, depuis un autre fil."""

    def __init__(self):
        self.pending: queue.Queue[PageChange] = queue.Queue()

    async def changes(self):
        while True:
            try:
                yield self.pending.get_nowait()
            except queue.Empty:
                await asyncio.sleep(0.02)


@pytest.fixture
def server():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("notes", "index", "Notes")
    changes = Changes()
    app = create_app(repo, accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k", page_changes=changes)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    while not srv.started:
        time.sleep(0.02)
    yield port, changes
    srv.should_exit = True
    thread.join(timeout=5)


def login(port) -> str:
    connection = http.client.HTTPConnection("127.0.0.1", port)
    connection.request("POST", "/api/connexion", body=json.dumps({"login": "laurent", "password": "x"}),
                       headers={"Content-Type": "application/json"})
    response = connection.getresponse()
    response.read()
    return response.getheader("set-cookie").split(";")[0]


def open_events(port, workspace, cookie=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request("GET", f"/api/workspaces/{workspace}/events", headers={"Cookie": cookie} if cookie else {})
    return connection.getresponse()


def next_event(response) -> dict:
    data = None
    while True:
        line = response.fp.readline().decode().rstrip("\n")
        if line.startswith("data: "):
            data = json.loads(line[6:])
        elif line == "" and data is not None:
            return data


def test_the_browser_is_told_about_changes_in_its_workspace_only(server):
    port, changes = server
    events = open_events(port, "doc", login(port))
    assert events.status == 200
    assert events.getheader("content-type").startswith("text/event-stream")

    changes.pending.put(PageChange("notes", PageId.parse("index")))
    changes.pending.put(PageChange("doc", PageId.parse("accueil")))

    assert next_event(events) == {"page": "accueil"}


def test_events_need_a_login(server):
    port, _ = server

    assert open_events(port, "doc").status == 401

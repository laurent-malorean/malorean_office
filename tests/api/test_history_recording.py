"""Le wiki enregistre une version après une modification, au nom de la personne connectée ou de la clé d'API."""

import time

import pytest
from fastapi.testclient import TestClient

from tests.api.test_page_events import Changes
from tests.application.test_version_recorder import History
from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.application.ports import ApiKey, PageChange
from wiki.domain.model import PageId


class Keys:
    def identify(self, key):
        return ApiKey("chatgpt", ("doc", "notes")) if key == "wiki_cle" else None


@pytest.fixture
def setup():
    from wiki.api.app import create_app

    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("notes", "index", "Notes")
    changes, history = Changes(), History()
    app = create_app(repo, accounts=InMemoryAccounts({"laurent": "x", "marie": "x"}), api_keys=Keys(), secret_key="k",
                     page_changes=changes, history=history, history_calm=0.1)
    with TestClient(app) as client:
        yield client, changes, history


MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "Authorization": "Bearer wiki_cle"}


def append_by_mcp(client, workspace, page):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "append_to_page", "arguments": {"workspace": workspace, "page": page, "markdown": "Ajout."}}}
    assert client.post("/api/mcp", json=body, headers=MCP_HEADERS).status_code == 200


def wait_for(history, count=1):
    for _ in range(100):
        if len(history.records) >= count:
            return history.records
        time.sleep(0.02)
    return history.records


def login(client, name="laurent"):
    client.post("/api/connexion", json={"login": name, "password": "x"})


def write(client, workspace, page, markdown):
    version = client.get(f"/api/workspaces/{workspace}/source/{page}").json()["version"]
    assert client.put(f"/api/workspaces/{workspace}/source/{page}",
                      json={"markdown": markdown, "version": version}).status_code == 200


def test_a_change_made_in_the_browser_is_signed_by_the_person_without_waiting_for_the_disk(setup):
    client, _, history = setup
    login(client)
    write(client, "doc", "accueil", "Nouveau.")

    assert wait_for(history) == [("doc", "laurent", "Modifié : accueil")]


def test_a_change_made_by_the_wiki_then_seen_on_the_disk_makes_one_version(setup):
    client, changes, history = setup
    login(client)
    write(client, "doc", "accueil", "Nouveau.")
    changes.pending.put(PageChange("doc", PageId.parse("accueil")))

    time.sleep(0.4)
    assert history.records == [("doc", "laurent", "Modifié : accueil")]


def test_two_people_writing_at_the_same_time_each_get_their_version(setup):
    client, _, history = setup
    login(client, "laurent")
    write(client, "doc", "accueil", "De Laurent.")
    login(client, "marie")
    write(client, "notes", "index", "De Marie.")

    assert sorted(wait_for(history, 2)) == [("doc", "laurent", "Modifié : accueil"), ("notes", "marie", "Modifié : index")]


def test_a_change_made_by_an_ai_is_signed_by_its_key(setup):
    client, _, history = setup
    append_by_mcp(client, "notes", "index")

    assert wait_for(history) == [("notes", "clé chatgpt", "Modifié : index")]


def test_a_change_from_elsewhere_is_signed_outside_the_wiki(setup):
    client, changes, history = setup

    changes.pending.put(PageChange("doc", PageId.parse("accueil")))

    assert wait_for(history) == [("doc", "hors du wiki", "Modifié : accueil")]

"""Une clé d'API qui donne accès à plusieurs workspaces : elle les voit tous (et seulement eux) ; le premier sert
quand le workspace n'est pas précisé."""

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import ApiKey
from wiki.domain.model import PageId

KEY = {"Authorization": "Bearer wiki_cle"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


class Keys:
    def identify(self, key: str):
        return ApiKey("chatgpt", ("doc", "notes")) if key == "wiki_cle" else None


@pytest.fixture
def repo() -> InMemoryWorkspaceRepository:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil", "Le dragon de la doc.")
    repo.add_page("notes", "index", "Notes", "Le dragon des notes.")
    repo.add_page("prive", "index", "Privé", "Le dragon privé.")
    return repo


@pytest.fixture
def client(repo):
    app = create_app(repo, accounts=InMemoryAccounts({}), api_keys=Keys(), secret_key="k")
    with TestClient(app) as client:
        yield client


def call(client, tool, **arguments):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    return client.post("/api/mcp", json=body, headers={**MCP_HEADERS, **KEY}).json()["result"]


def test_mcp_lists_the_workspaces_of_the_key_the_first_one_by_default(client):
    result = call(client, "list_workspaces")["structuredContent"]["workspaces"]

    assert result == [
        {"workspace": "doc", "main_page": "accueil", "title": "Accueil", "default": True},
        {"workspace": "notes", "main_page": "index", "title": "Notes", "default": False},
    ]


def test_mcp_reads_and_writes_in_any_workspace_of_the_key(client, repo):
    default = call(client, "read_page", page="accueil")["structuredContent"]
    other = call(client, "read_page", page="index", workspace="notes")["structuredContent"]
    call(client, "append_to_page", page="index", workspace="notes", markdown="Ajout.")

    assert default["workspace"] == "doc"
    assert other["workspace"] == "notes" and other["title"] == "Notes"
    assert "Ajout." in repo.read_source("notes", PageId.parse("index")).markdown


def test_mcp_does_not_see_the_other_workspaces(client):
    result = call(client, "read_page", page="index", workspace="prive")

    assert result["isError"] is True and "introuvable" in result["content"][0]["text"]


def test_mcp_searches_every_workspace_of_the_key_unless_one_is_given(client):
    everywhere = call(client, "search_pages", query="dragon")["structuredContent"]["result"]
    one = call(client, "search_pages", query="dragon", workspace="notes")["structuredContent"]["result"]

    assert sorted(r["workspace"] for r in everywhere) == ["doc", "notes"]
    assert [r["workspace"] for r in one] == ["notes"]


def test_gpt_lists_and_searches_the_workspaces_of_the_key(client):
    listed = client.get("/api/gpt/workspaces", headers=KEY).json()
    found = client.get("/api/gpt/search", params={"q": "dragon"}, headers=KEY).json()
    other = client.get("/api/gpt/page", params={"workspace": "notes", "page": "index"}, headers=KEY)
    hidden = client.get("/api/gpt/page", params={"workspace": "prive", "page": "index"}, headers=KEY)

    assert [w["workspace"] for w in listed] == ["doc", "notes"]
    assert sorted(r["workspace"] for r in found) == ["doc", "notes"]
    assert other.status_code == 200
    assert hidden.status_code == 404


def test_the_web_api_shows_only_the_workspaces_of_the_key(client):
    assert [w["name"] for w in client.get("/api/workspaces", headers=KEY).json()] == ["doc", "notes"]
    assert client.get("/api/workspaces/notes/pages/index", headers=KEY).status_code == 200
    assert client.get("/api/workspaces/prive/pages/index", headers=KEY).status_code == 404

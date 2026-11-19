"""Déplacer une page : API web, ChatGPT et MCP."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.application.ports import ApiKey
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

KEY = {"Authorization": "Bearer wiki_cle"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


class Keys:
    def identify(self, key):
        return ApiKey("chatgpt", "doc") if key == "wiki_cle" else None


@pytest.fixture
def client(tmp_path: Path):
    for path, body in [("accueil", "[A](accueil/a.md)\n\n[B](accueil/b.md)\n"), ("accueil/a", ""), ("accueil/b", "B.\n")]:
        file = tmp_path / "doc" / "wiki" / f"{path}.md"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"---\ntitle: {path[-1].upper()}\n---\n{body}", encoding="utf-8")
    app = create_app(FileSystemWorkspaceRepository(tmp_path), accounts=InMemoryAccounts({"laurent": "x"}), api_keys=Keys(), secret_key="k")
    with TestClient(app) as client:
        yield client


def test_move_from_the_web_interface(client):
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})

    response = client.post("/api/workspaces/doc/move/accueil/b", json={"parent": "accueil/a"})

    assert response.status_code == 200
    assert response.json() == {"id": "accueil/a/b", "title": "B"}
    assert client.get("/api/workspaces/doc/pages/accueil/a/b").status_code == 200


def test_impossible_moves_are_explained(client):
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})

    response = client.post("/api/workspaces/doc/move/accueil", json={"parent": "accueil/a"})

    assert response.status_code == 422
    assert "principale" in response.json()["detail"]


def test_move_by_chatgpt(client):
    response = client.post("/api/gpt/move", json={"workspace": "doc", "page": "accueil/b", "parent": "accueil/a"}, headers=KEY)

    assert response.status_code == 200
    assert response.json()["page"] == "accueil/a/b"


def test_move_by_mcp(client):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "move_page", "arguments": {"workspace": "doc", "page": "accueil/b", "parent": "accueil/a"}}}

    result = client.post("/api/mcp", json=body, headers={**MCP_HEADERS, **KEY}).json()["result"]

    assert result["structuredContent"]["page"] == "accueil/a/b"

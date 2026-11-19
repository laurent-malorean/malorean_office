"""Cartes mentales pour une IA (MCP et API du GPT) : créer, lire, et modifier nœud par nœud sans réécrire la carte."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.application.ports import ApiKey
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

KEY = {"Authorization": "Bearer wiki_cle"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json", **KEY}
FILE = "doc/wiki/accueil/plan.md"


class Keys:
    def identify(self, key):
        return ApiKey("chatgpt", "doc") if key == "wiki_cle" else None


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nIntro.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root):
    app = create_app(FileSystemWorkspaceRepository(root), accounts=InMemoryAccounts({}), api_keys=Keys(), secret_key="k")
    with TestClient(app) as client:
        yield client


def call(client, tool, **arguments):
    arguments.setdefault("workspace", "doc")
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    return client.post("/api/mcp", json=body, headers=MCP_HEADERS).json()["result"]


def body(root):
    return (root / FILE).read_text(encoding="utf-8").split("---\n", 2)[2]


def test_an_ai_builds_a_mindmap_node_by_node_with_mcp(root, client):
    created = call(client, "create_mindmap", parent="accueil", title="Plan")["structuredContent"]
    assert created["page"] == "accueil/plan"

    root_node = call(client, "add_mindmap_node", page="accueil/plan", text="Objectifs", color="vert")["structuredContent"]
    assert root_node["node"] == "0"
    call(client, "add_mindmap_node", page="accueil/plan", parent_node="0", text="Clients", note="- PME\n- ETI")
    call(client, "add_mindmap_node", page="accueil/plan", text="Risques")
    call(client, "move_mindmap_node", page="accueil/plan", node="1", new_parent_node="0")
    call(client, "update_mindmap_node", page="accueil/plan", node="0.0", text="Clients pro", color="rouge")
    after_delete = call(client, "delete_mindmap_node", page="accueil/plan", node="0.1")["structuredContent"]

    assert body(root) == "- Objectifs <!-- couleur: vert -->\n  - Clients pro <!-- couleur: rouge -->\n    > - PME\n    > - ETI\n"
    assert after_delete["nodes"] == [{"node": "0", "text": "Objectifs", "note": None, "color": "vert", "children": [
        {"node": "0.0", "text": "Clients pro", "note": "- PME\n- ETI", "color": "rouge", "children": []},
    ]}]
    read = call(client, "read_mindmap", page="accueil/plan")["structuredContent"]
    assert read["title"] == "Plan" and read["nodes"] == after_delete["nodes"]


def test_errors_are_explained_to_the_ai(client):
    call(client, "create_mindmap", parent="accueil", title="Plan")
    call(client, "add_mindmap_node", page="accueil/plan", text="Objectifs")

    unknown = call(client, "update_mindmap_node", page="accueil/plan", node="7", text="x")
    loop = call(client, "add_mindmap_node", page="accueil/plan", parent_node="0", text="A")
    loop = call(client, "move_mindmap_node", page="accueil/plan", node="0", new_parent_node="0.0")
    color = call(client, "update_mindmap_node", page="accueil/plan", node="0", color="fuchsia")
    not_a_map = call(client, "read_mindmap", page="accueil")
    roots = call(client, "set_page_property", page="accueil/plan", name="racines", value="x")

    for result, words in ((unknown, "introuvable"), (loop, "propre branche"), (color, "couleur"), (not_a_map, "carte mentale"),
                          (roots, "racines")):
        assert result["isError"] is True and words in result["content"][0]["text"]


def test_the_gpt_api_offers_the_same_operations(root, client):
    assert client.post("/api/gpt/mindmaps", json={"workspace": "doc", "parent": "accueil", "title": "Plan"}, headers=KEY).status_code == 201
    page = {"workspace": "doc", "page": "accueil/plan"}

    added = client.post("/api/gpt/mindmap/nodes", json={**page, "text": "Objectifs"}, headers=KEY).json()
    client.post("/api/gpt/mindmap/nodes", json={**page, "text": "Clients", "parent_node": "0"}, headers=KEY)
    client.post("/api/gpt/mindmap/nodes", json={**page, "text": "Risques"}, headers=KEY)
    client.post("/api/gpt/mindmap/node/move", json={**page, "node": "1", "new_parent_node": "0"}, headers=KEY)
    client.post("/api/gpt/mindmap/node", json={**page, "node": "0", "color": "cyan"}, headers=KEY)
    client.post("/api/gpt/mindmap/node/delete", json={**page, "node": "0.0"}, headers=KEY)
    read = client.get("/api/gpt/mindmap", params=page, headers=KEY).json()

    assert added["node"] == "0"
    assert body(root) == "- Objectifs <!-- couleur: cyan -->\n  - Risques\n"
    assert read["nodes"][0]["children"] == [{"node": "0.0", "text": "Risques", "children": []}]
    unknown = client.post("/api/gpt/mindmap/node/delete", json={**page, "node": "9"}, headers=KEY)
    assert unknown.status_code == 404

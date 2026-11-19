"""Kanban pour une IA (serveur MCP) : créer un tableau, le lire, ajouter une carte, la modifier, la déplacer, carte par carte,
sans réécrire le tableau."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.application.ports import ApiKey
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

KEY = {"Authorization": "Bearer wiki_cle"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json", **KEY}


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


def content(client, tool, **arguments):
    result = call(client, tool, **arguments)
    assert not result.get("isError"), result
    return result["structuredContent"]


def titles(board):
    return {column["title"]: [card["title"] for card in column["cards"]] for column in board["columns"]}


def test_an_ai_creates_a_board_adds_cards_and_reads_it(client):
    board = content(client, "create_kanban", parent="accueil", title="Projet démo")
    assert board["page"] == "accueil/projet-demo"

    card = content(client, "add_kanban_card", board=board["page"], column="À faire", title="Préparer la démo",
                   description="Pour **lundi**.", color="rouge", due="2026-11-10", tags=["Urgent"])
    content(client, "add_kanban_card", board=board["page"], column="À faire", title="Relire le contrat")

    read = content(client, "read_kanban", board=board["page"])
    assert titles(read) == {"À faire": ["Préparer la démo", "Relire le contrat"], "En cours": [], "Fait": []}
    first = read["columns"][0]["cards"][0]
    assert (first["page"], first["description"], first["color"], first["due"], first["tags"]) == (
        card["page"], "Pour **lundi**.", "rouge", "2026-11-10", ["Urgent"])


def test_an_ai_changes_only_what_it_gives_and_keeps_the_column(client):
    content(client, "create_kanban", parent="accueil", title="Projet démo")
    card = content(client, "add_kanban_card", board="accueil/projet-demo", column="En cours", title="Livrer", color="vert")

    saved = content(client, "update_kanban_card", card=card["page"], title="Livrer la V1", tags=["Client"])

    first = content(client, "read_kanban", board="accueil/projet-demo")["columns"][1]["cards"][0]
    assert (first["title"], first["color"], first["tags"], first["version"]) == ("Livrer la V1", "vert", ["Client"], saved["version"])


def test_an_ai_moves_a_card_to_another_column_at_a_place(client):
    content(client, "create_kanban", parent="accueil", title="Projet démo")
    for title in ("A", "B"):
        content(client, "add_kanban_card", board="accueil/projet-demo", column="Fait", title=title)
    c = content(client, "add_kanban_card", board="accueil/projet-demo", column="À faire", title="C")

    content(client, "move_kanban_card", card=c["page"], column="Fait", position=1)
    assert titles(content(client, "read_kanban", board="accueil/projet-demo"))["Fait"] == ["C", "A", "B"]

    content(client, "move_kanban_card", card=c["page"], column="Fait")  # sans place : en dernier
    assert titles(content(client, "read_kanban", board="accueil/projet-demo"))["Fait"] == ["A", "B", "C"]


def test_a_refused_change_comes_back_as_a_readable_message(client):
    content(client, "create_kanban", parent="accueil", title="Projet démo")

    result = call(client, "add_kanban_card", board="accueil/projet-demo", column="Inconnue", title="X")

    assert result["isError"] is True and "Inconnue" in result["content"][0]["text"]

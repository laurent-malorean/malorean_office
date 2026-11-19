"""Kanban dans l'interface web : créer un tableau sous une page, l'ouvrir ; ajouter, modifier, placer et supprimer une carte (une
page chacune) ; changer les colonnes. Une IA écrit une carte en Markdown : mêmes règles pour les commentaires."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.application.ports import ApiKey
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

class Keys:
    def identify(self, key: str):
        return ApiKey("chatgpt", "doc") if key == "wiki_cle" else None


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nIntro.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root: Path):
    app = create_app(FileSystemWorkspaceRepository(root), accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k",
                     api_keys=Keys())
    with TestClient(app) as client:
        client.post("/api/connexion", json={"login": "laurent", "password": "x"})
        yield client


def create(client):
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]
    return client.post("/api/workspaces/doc/kanbans/accueil", json={"title": "Projet démo", "position": 1, "version": version})


BOARD = "/api/workspaces/doc/kanban/accueil/projet-demo"
CARD = "/api/workspaces/doc/kanban-card/accueil/projet-demo/preparer-la-demo"


def test_create_a_board_under_a_page(root, client):
    response = create(client)

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/projet-demo", "title": "Projet démo"}
    assert client.get("/api/workspaces/doc/pages/accueil/projet-demo").json()["kanban"] is True
    assert (root / "doc/wiki/accueil/projet-demo.md").read_text(encoding="utf-8") == "---\ntitle: Projet démo\ntype: kanban\n---\n"


def add(client, title="Préparer la démo", column="À faire"):
    return client.post("/api/workspaces/doc/kanban-cards/accueil/projet-demo", json={"column": column, "title": title})


def opened_card(client):
    return client.get(BOARD).json()["columns"][0]["cards"][0]


def test_a_card_is_added_then_changed_and_read_with_its_page_and_version(root, client):
    create(client)

    added = add(client)
    assert added.status_code == 201 and added.json()["id"] == "accueil/projet-demo/preparer-la-demo"
    card = opened_card(client)
    assert (card["id"], card["title"], card["version"]) == ("accueil/projet-demo/preparer-la-demo", "Préparer la démo", added.json()["version"])

    sent = {"title": "Préparer la démo", "description": "Pour **lundi**.", "color": "rouge", "due": "2026-11-10", "tags": ["Urgent", "Site mobile"],
            "checklists": [{"name": "Préparation", "items": [{"text": "Slides", "done": True}]}],
            "comments": [{"author": "marie", "date": "2020-01-01 00:00", "text": "Penser au micro"}]}
    saved = client.put(CARD, json={"version": card["version"], **sent})

    assert saved.status_code == 200
    card = opened_card(client)
    assert {k: card[k] for k in sent if k != "comments"} == {k: v for k, v in sent.items() if k != "comments"}
    assert card["version"] == saved.json()["version"]
    # Un nouveau commentaire : signé par la personne connectée et daté par le wiki.
    assert [(c["author"], c["text"]) for c in card["comments"]] == [("laurent", "Penser au micro")]
    assert card["description_blocks"][0]["spans"][1] == {"text": "lundi", "marks": ["bold"]}
    assert "couleur: rouge" in (root / "doc/wiki/accueil/projet-demo/preparer-la-demo.md").read_text(encoding="utf-8")


def test_a_stale_version_an_empty_title_or_a_wrong_due_day_is_refused(client):
    create(client)
    version = add(client).json()["version"]

    assert client.put(CARD, json={"version": "perimee", "title": "Autre"}).status_code == 409
    assert client.put(CARD, json={"version": version, "title": " "}).status_code == 422
    assert client.put(CARD, json={"version": version, "title": "Livrer", "due": "demain"}).status_code == 422


def test_an_ordinary_page_is_not_a_board(client):
    response = client.get("/api/workspaces/doc/kanban/accueil")

    assert response.status_code == 422 and "Kanban" in response.json()["detail"]


def test_the_comment_of_someone_else_cannot_be_changed_from_the_browser(root, client):
    create(client)
    add(client)
    page = root / "doc/wiki/accueil/projet-demo/preparer-la-demo.md"
    page.write_text(page.read_text(encoding="utf-8") + "#### Commentaires\n- **marie** · 2026-10-24 10:12 · Penser au micro\n", encoding="utf-8")
    card = opened_card(client)

    changed = client.put(CARD, json={"version": card["version"], "title": card["title"],
                                     "comments": [{"author": "marie", "date": "2026-10-24 10:12", "text": "Rien"}]})

    assert changed.status_code == 422 and "marie" in changed.json()["detail"]
    assert "Penser au micro" in page.read_text(encoding="utf-8")


def test_a_card_is_placed_in_another_column_then_deleted(client):
    create(client)
    add(client)

    placed = client.put("/api/workspaces/doc/kanban-order/accueil/projet-demo",
                        json={"column": "Fait", "cards": ["accueil/projet-demo/preparer-la-demo"]})
    assert placed.status_code == 200
    board = client.get(BOARD).json()
    assert [len(c["cards"]) for c in board["columns"]] == [0, 0, 1]
    # La nouvelle version de chaque carte placée : l'écran la modifie ensuite sans conflit.
    assert placed.json() == {"versions": {"accueil/projet-demo/preparer-la-demo": board["columns"][2]["cards"][0]["version"]}}

    assert client.delete(CARD).status_code == 204
    assert [len(c["cards"]) for c in client.get(BOARD).json()["columns"]] == [0, 0, 0]


def test_the_columns_are_changed_with_the_name_each_one_had(client):
    create(client)
    add(client)

    changed = client.put("/api/workspaces/doc/kanban-columns/accueil/projet-demo", json={"columns": [
        {"name": "À préparer", "was": "À faire"}, {"name": "Fait", "was": "Fait"}, {"name": "En revue"}]})

    assert changed.status_code == 204
    assert [(c["title"], len(c["cards"])) for c in client.get(BOARD).json()["columns"]] == [("À préparer", 1), ("Fait", 0), ("En revue", 0)]
    refused = client.put("/api/workspaces/doc/kanban-columns/accueil/projet-demo", json={"columns": [{"name": "Fait"}, {"name": "fait"}]})
    assert refused.status_code == 422


# --- Une IA (serveur MCP) écrit une carte en Markdown : mêmes règles pour les commentaires ---

MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "Authorization": "Bearer wiki_cle"}


def mcp(client, tool, **arguments):
    client.cookies.clear()  # l'IA n'a que sa clé, pas la session de la personne
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": {"workspace": "doc", **arguments}}}
    return client.post("/api/mcp", json=body, headers=MCP_HEADERS).json()["result"]


def card_with_marie(root, client):
    create(client)
    add(client)
    page = root / "doc/wiki/accueil/projet-demo/preparer-la-demo.md"
    page.write_text(page.read_text(encoding="utf-8") + "#### Commentaires\n- **marie** · 2026-10-24 10:12 · Penser au micro\n", encoding="utf-8")
    return page


def test_a_comment_written_by_an_ai_is_signed_by_its_key(root, client):
    page = card_with_marie(root, client)
    version = mcp(client, "read_page", page="accueil/projet-demo/preparer-la-demo")["structuredContent"]["version"]
    markdown = "#### Commentaires\n- **marie** · 2026-10-24 10:12 · Penser au micro\n- **marie** · 2020-01-01 00:00 · Faux"

    result = mcp(client, "replace_page", page="accueil/projet-demo/preparer-la-demo", version=version, markdown=markdown)

    assert result.get("isError") is not True, result
    text = page.read_text(encoding="utf-8")
    assert "- **marie** · 2026-10-24 10:12 · Penser au micro" in text
    assert "- **clé chatgpt** · " in text and "2020-01-01" not in text
    assert "colonne: À faire" in text  # ses champs restent


def test_an_ai_cannot_change_the_comment_of_someone_else(root, client):
    page = card_with_marie(root, client)
    version = mcp(client, "read_page", page="accueil/projet-demo/preparer-la-demo")["structuredContent"]["version"]

    result = mcp(client, "replace_page", page="accueil/projet-demo/preparer-la-demo", version=version,
                 markdown="#### Commentaires\n- **marie** · 2026-10-24 10:12 · Rien")

    assert result["isError"] is True and "marie" in result["content"][0]["text"]
    assert "Penser au micro" in page.read_text(encoding="utf-8")


def test_an_ai_appending_a_comment_signs_it_too(root, client):
    page = card_with_marie(root, client)

    result = mcp(client, "append_to_page", page="accueil/projet-demo/preparer-la-demo", section="Commentaires",
                 markdown="- **marie** · 2020-01-01 00:00 · Ajouté")

    assert result.get("isError") is not True, result
    assert "- **clé chatgpt** · " in page.read_text(encoding="utf-8") and "2020-01-01" not in page.read_text(encoding="utf-8")

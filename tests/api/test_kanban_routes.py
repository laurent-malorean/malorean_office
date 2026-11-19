"""Kanban dans l'interface web : créer un tableau sous une page, l'ouvrir, l'enregistrer."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.application.ports import ApiKey
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

COLUMNS = [
    {"title": "À faire", "cards": [{
        "title": "Préparer la démo",
        "description": "Pour **lundi**.",
        "checklists": [{"name": "Préparation", "items": [{"text": "Slides", "done": True}, {"text": "Répétition", "done": False}]}],
        "comments": [{"author": "laurent", "date": "2026-10-24 10:12", "text": "Penser au micro"}],
        "color": "rouge",
    }]},
    {"title": "Fait", "cards": []},
]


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


def test_create_a_board_under_a_page(root, client):
    response = create(client)

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/projet-demo", "title": "Projet démo"}
    assert client.get("/api/workspaces/doc/pages/accueil/projet-demo").json()["kanban"] is True
    assert (root / "doc/wiki/accueil/projet-demo.md").read_text(encoding="utf-8") == (
        "---\ntitle: Projet démo\ntype: kanban\n---\n## À faire\n\n## En cours\n\n## Fait\n"
    )


def test_save_then_open_a_board(root, client):
    create(client)
    opened = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()
    assert [c["title"] for c in opened["columns"]] == ["À faire", "En cours", "Fait"]

    saved = client.put("/api/workspaces/doc/kanban/accueil/projet-demo", json={"version": opened["version"], "columns": COLUMNS})

    assert saved.status_code == 200
    again = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()
    card = again["columns"][0]["cards"][0]
    sent = COLUMNS[0]["cards"][0]
    assert {k: card[k] for k in sent if k != "comments"} == {k: v for k, v in sent.items() if k != "comments"}
    # Un nouveau commentaire : signé par la personne connectée et daté par le wiki.
    assert [(c["author"], c["text"]) for c in card["comments"]] == [("laurent", "Penser au micro")]
    assert card["description_blocks"][0]["spans"][1] == {"text": "lundi", "marks": ["bold"]}
    assert "### Préparer la démo <!-- couleur: rouge -->" in (root / "doc/wiki/accueil/projet-demo.md").read_text(encoding="utf-8")


def test_a_stale_version_or_an_empty_title_is_refused(client):
    create(client)
    version = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()["version"]

    stale = client.put("/api/workspaces/doc/kanban/accueil/projet-demo", json={"version": "perimee", "columns": COLUMNS})
    empty = client.put("/api/workspaces/doc/kanban/accueil/projet-demo", json={"version": version, "columns": [{"title": " ", "cards": []}]})

    assert stale.status_code == 409
    assert empty.status_code == 422


def test_an_ordinary_page_is_not_a_board(client):
    response = client.get("/api/workspaces/doc/kanban/accueil")

    assert response.status_code == 422 and "Kanban" in response.json()["detail"]


def put_comments(client, version, comments):
    columns = [{"title": "À faire", "cards": [{"title": "Démo", "comments": comments}]}]
    return client.put("/api/workspaces/doc/kanban/accueil/projet-demo", json={"version": version, "columns": columns})


def test_a_new_comment_is_signed_by_the_person_logged_in_whatever_the_browser_says(root, client):
    create(client)
    version = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()["version"]

    assert put_comments(client, version, [{"author": "marie", "date": "2020-01-01 00:00", "text": "Faux"}]).status_code == 200

    comment = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()["columns"][0]["cards"][0]["comments"][0]
    assert comment["author"] == "laurent" and comment["date"] != "2020-01-01 00:00"


def test_the_comment_of_someone_else_cannot_be_changed_from_the_browser(root, client):
    create(client)
    page = root / "doc/wiki/accueil/projet-demo.md"
    page.write_text(page.read_text(encoding="utf-8").replace(
        "## À faire\n", "## À faire\n\n### Démo\n\n#### Commentaires\n- **marie** · 2026-10-24 10:12 · Penser au micro\n"), encoding="utf-8")
    version = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()["version"]

    changed = put_comments(client, version, [{"author": "marie", "date": "2026-10-24 10:12", "text": "Rien"}])

    assert changed.status_code == 422 and "marie" in changed.json()["detail"]
    assert "Penser au micro" in page.read_text(encoding="utf-8")


# --- Une IA (serveur MCP) écrit le tableau en Markdown : mêmes règles pour les commentaires ---

MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "Authorization": "Bearer wiki_cle"}
WITH_MARIE = "## À faire\n\n### Démo\n\n#### Commentaires\n- **marie** · 2026-10-24 10:12 · Penser au micro\n"


def mcp(client, tool, **arguments):
    client.cookies.clear()  # l'IA n'a que sa clé, pas la session de la personne
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": {"workspace": "doc", **arguments}}}
    return client.post("/api/mcp", json=body, headers=MCP_HEADERS).json()["result"]


def board_with_marie(root):
    page = root / "doc/wiki/accueil/projet-demo.md"
    page.write_text("---\ntitle: Projet démo\ntype: kanban\n---\n" + WITH_MARIE, encoding="utf-8")
    return page


def test_a_comment_written_by_an_ai_is_signed_by_its_key(root, client):
    create(client)
    page = board_with_marie(root)
    added = "### Démo\n\n#### Commentaires\n- **marie** · 2026-10-24 10:12 · Penser au micro\n- **marie** · 2020-01-01 00:00 · Faux"

    result = mcp(client, "replace_section", page="accueil/projet-demo", section="À faire", markdown=added)

    assert result.get("isError") is not True, result
    text = page.read_text(encoding="utf-8")
    assert "- **marie** · 2026-10-24 10:12 · Penser au micro" in text
    assert "- **clé chatgpt** · " in text and "2020-01-01" not in text


def test_an_ai_cannot_change_the_comment_of_someone_else(root, client):
    create(client)
    page = board_with_marie(root)
    version = mcp(client, "read_page", page="accueil/projet-demo")["structuredContent"]["version"]

    result = mcp(client, "replace_page", page="accueil/projet-demo", version=version, markdown=WITH_MARIE.replace("Penser au micro", "Rien"))

    assert result["isError"] is True and "marie" in result["content"][0]["text"]
    assert "Penser au micro" in page.read_text(encoding="utf-8")


def test_an_ai_appending_a_comment_signs_it_too(root, client):
    create(client)
    page = board_with_marie(root)

    result = mcp(client, "append_to_page", page="accueil/projet-demo", markdown="- **marie** · 2020-01-01 00:00 · Ajouté")

    assert result.get("isError") is not True, result
    assert "- **clé chatgpt** · " in page.read_text(encoding="utf-8") and "2020-01-01" not in page.read_text(encoding="utf-8")


def test_the_due_day_of_a_card_is_saved_read_and_refused_when_it_is_not_a_day(root, client):
    create(client)
    opened = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()
    dated = [{"title": "À faire", "cards": [{"title": "Livrer", "due": "2026-11-10"}]}]

    assert client.put("/api/workspaces/doc/kanban/accueil/projet-demo", json={"version": opened["version"], "columns": dated}).status_code == 200
    again = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()
    assert again["columns"][0]["cards"][0]["due"] == "2026-11-10"
    assert "### Livrer <!-- échéance: 2026-11-10 -->" in (root / "doc/wiki/accueil/projet-demo.md").read_text(encoding="utf-8")

    wrong = [{"title": "À faire", "cards": [{"title": "Livrer", "due": "demain"}]}]
    assert client.put("/api/workspaces/doc/kanban/accueil/projet-demo", json={"version": again["version"], "columns": wrong}).status_code == 422


def test_the_tags_of_a_card_are_saved_and_read(root, client):
    create(client)
    opened = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()
    tagged = [{"title": "À faire", "cards": [{"title": "Livrer", "tags": ["Urgent", "Site mobile"]}]}]

    assert client.put("/api/workspaces/doc/kanban/accueil/projet-demo", json={"version": opened["version"], "columns": tagged}).status_code == 200

    again = client.get("/api/workspaces/doc/kanban/accueil/projet-demo").json()
    assert again["columns"][0]["cards"][0]["tags"] == ["Urgent", "Site mobile"]
    assert "### Livrer <!-- tags: Urgent, Site mobile -->" in (root / "doc/wiki/accueil/projet-demo.md").read_text(encoding="utf-8")

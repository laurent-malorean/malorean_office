"""Kanban dans l'interface web : créer un tableau sous une page, l'ouvrir, l'enregistrer."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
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


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nIntro.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root: Path):
    app = create_app(FileSystemWorkspaceRepository(root), accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k")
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
    assert {k: card[k] for k in COLUMNS[0]["cards"][0]} == COLUMNS[0]["cards"][0]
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

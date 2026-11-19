"""Le type de page Kanban est retiré, le CRM le remplace : on ne crée plus de tableau ; une ancienne page Kanban et ses cartes
s'ouvrent comme des pages ordinaires, texte et propriétés tels quels."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

BOARD = "---\ntitle: Projet démo\ntype: kanban\ncolonnes: '[\"À faire\", \"Fait\"]'\n---\n"
CARD = "---\ntitle: Préparer la démo\ntype: kanban-carte\ncolonne: À faire\nrang: 1\n---\nLa description.\n"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki/accueil/projet-demo").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n[Projet démo](accueil/projet-demo.md)\n", encoding="utf-8")
    (tmp_path / "doc/wiki/accueil/projet-demo.md").write_text(BOARD, encoding="utf-8")
    (tmp_path / "doc/wiki/accueil/projet-demo/preparer-la-demo.md").write_text(CARD, encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root: Path):
    app = create_app(FileSystemWorkspaceRepository(root), accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k")
    with TestClient(app) as client:
        client.post("/api/connexion", json={"login": "laurent", "password": "x"})
        yield client


def test_a_board_can_no_longer_be_created(client):
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]

    response = client.post("/api/workspaces/doc/kanbans/accueil", json={"title": "Nouveau", "position": 1, "version": version})

    assert response.status_code in (404, 405)


def test_a_former_board_opens_as_an_ordinary_page_with_its_cards_as_sub_pages(root, client):
    page = client.get("/api/workspaces/doc/pages/accueil/projet-demo").json()

    assert "kanban" not in page
    assert page["children"] == [{"id": "accueil/projet-demo/preparer-la-demo", "title": "Préparer la démo"}]
    assert client.get("/api/workspaces/doc/kanban/accueil/projet-demo").status_code == 404
    assert (root / "doc/wiki/accueil/projet-demo.md").read_text(encoding="utf-8") == BOARD


def test_a_former_card_opens_as_an_ordinary_page_with_its_text_and_properties(client):
    page = client.get("/api/workspaces/doc/pages/accueil/projet-demo/preparer-la-demo").json()

    assert "La description." in str(page["blocks"])
    assert {p["name"]: p["value"] for p in page["properties"]}["colonne"] == "À faire"

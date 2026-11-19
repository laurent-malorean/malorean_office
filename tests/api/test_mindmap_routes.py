"""MindMapping : sa page s'affiche dans le wiki (lecture seule pour l'instant)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.mindmap import FileMindMaps
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "Mon-Projet/wiki").mkdir(parents=True)
    (tmp_path / "Mon-Projet/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root: Path):
    app = create_app(
        FileSystemWorkspaceRepository(root), accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k",
        mindmaps=FileMindMaps(root),
    )
    with TestClient(app) as client:
        client.post("/api/connexion", json={"login": "laurent", "password": "x"})
        yield client


def test_the_page_of_the_mindmapping_is_shown(root, client):
    (root / "Mon-Projet/mindmapping").mkdir()
    (root / "Mon-Projet/mindmapping/mon-projet.md").write_text("---\ntitle: Carte\n---\nUne idée.\n", encoding="utf-8")

    mindmap = client.get("/api/workspaces/Mon-Projet/mindmapping").json()

    assert mindmap["exists"] is True and mindmap["title"] == "Carte"
    assert mindmap["blocks"] == [{"type": "paragraph", "spans": [{"text": "Une idée.", "marks": []}]}]


def test_a_workspace_without_mindmapping_page_shows_it_empty(client):
    assert client.get("/api/workspaces/Mon-Projet/mindmapping").json() == {
        "exists": False, "file": "Mon-Projet/mindmapping/mon-projet.md", "blocks": [],
    }


def test_an_unknown_workspace_has_no_mindmapping(client):
    assert client.get("/api/workspaces/inconnu/mindmapping").status_code == 404

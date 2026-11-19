"""Planning mensuel dans l'interface web : créer la page d'un mois sous une page."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository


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


def create(client, month="2026-11"):
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]
    return client.post("/api/workspaces/doc/monthly-plans/accueil", json={"month": month, "position": 1, "version": version})


def test_the_plan_of_a_month_is_created_as_a_page_of_columns(client, root):
    response = create(client)

    assert response.status_code == 201
    assert response.json()["title"] == "2026-11. Task"
    blocks = client.get("/api/workspaces/doc/pages/accueil/2026-11-task").json()["blocks"]
    assert {"type": "columns", "role": "column", "title": "Début mois"} in blocks
    assert {"type": "columns", "role": "column", "title": "Vendredi"} in blocks


def test_a_second_plan_for_the_same_month_is_refused(client):
    create(client)

    assert create(client).status_code == 409


def test_a_wrong_month_is_refused(client):
    response = create(client, "2026-13")

    assert response.status_code == 422
    assert "mois" in response.json()["detail"]

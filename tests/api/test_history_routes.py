"""Historique d'une page par l'API : versions, ancienne version, restauration."""

import pytest
from fastapi.testclient import TestClient

from tests.application.test_page_history import V1, V2, History
from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.domain.model import PageId


@pytest.fixture
def setup():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    client = TestClient(create_app(repo, accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k", history=History()))
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})
    return client, repo


def test_the_versions_of_a_page(setup):
    client, _ = setup

    assert client.get("/api/workspaces/doc/history/accueil").json() == [
        {"id": "v2", "date": "2026-10-14T10:00:00Z", "author": "clé chatgpt", "message": "Modifié : accueil"},
        {"id": "v1", "date": "2026-10-14T09:00:00Z", "author": "laurent", "message": "Modifié : accueil"},
    ]


def test_an_old_version(setup):
    client, _ = setup

    old = client.get("/api/workspaces/doc/versions/v1/accueil").json()

    assert old["title"] == "Accueil d'avant"
    assert old["blocks"][0]["spans"][0]["text"] == "Ancien texte."
    assert client.get("/api/workspaces/doc/versions/inconnue/accueil").status_code == 404


def test_restore_a_version(setup):
    client, repo = setup
    current = client.get("/api/workspaces/doc/pages/accueil").json()["version"]

    response = client.post("/api/workspaces/doc/versions/v1/restore/accueil", json={"version": current})

    assert response.status_code == 200
    assert repo.read_file("doc", PageId.parse("accueil")) == History.texts["v1"]
    assert client.post("/api/workspaces/doc/versions/v1/restore/accueil", json={"version": current}).status_code == 409


def test_without_history_the_list_is_empty(setup):
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    client = TestClient(create_app(repo, accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k"))
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})

    assert client.get("/api/workspaces/doc/history/accueil").json() == []

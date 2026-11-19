"""Taille des requêtes : un envoi volumineux est refusé avant d'être lu en mémoire."""

from fastapi.testclient import TestClient

from tests.api.test_auth import Clock, login
from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import MAX_LOGIN_BYTES, MAX_REQUEST_BYTES, create_app


def make_client() -> TestClient:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    app = create_app(repo, accounts=InMemoryAccounts({"laurent": "s3cret"}), secret_key="k", clock=Clock())
    return TestClient(app)


def chunks(total: int, size: int = 64 * 1024):
    """Un corps envoyé morceau par morceau, sans taille annoncée."""
    for _ in range(total // size):
        yield b" " * size


def test_a_login_announcing_a_huge_body_is_refused_without_reading_it():
    response = make_client().post(
        "/api/connexion", content=b"x" * (MAX_LOGIN_BYTES + 1), headers={"content-type": "application/json"}
    )

    assert response.status_code == 413
    assert response.json() == {"detail": "Requête trop volumineuse."}


def test_a_login_sent_in_pieces_is_stopped_once_too_big():
    response = make_client().post(
        "/api/connexion", content=chunks(MAX_LOGIN_BYTES * 4), headers={"content-type": "application/json"}
    )

    assert response.status_code == 413


def test_a_normal_login_still_works():
    assert login(make_client()).status_code == 200


def test_login_and_password_have_a_maximum_length():
    client = make_client()

    assert client.post("/api/connexion", json={"login": "a" * 65, "password": "s3cret"}).status_code == 422
    assert client.post("/api/connexion", json={"login": "laurent", "password": "p" * 1025}).status_code == 422


def test_other_api_routes_refuse_a_body_above_their_own_limit():
    client = make_client()
    login(client)

    response = client.put(
        "/api/workspaces/doc/source/accueil",
        content=b"x" * (MAX_REQUEST_BYTES + 1),
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 413


def test_a_large_page_stays_well_below_the_limit():
    # Les plus grosses pages mesurées font environ 300 Ko.
    assert MAX_REQUEST_BYTES >= 5 * 1024 * 1024

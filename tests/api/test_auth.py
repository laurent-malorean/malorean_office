from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.api.security import InMemoryRevokedSessions, SessionSigner
from wiki.application.ports import ApiKey

TWELVE_HOURS = 12 * 3600


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def accounts() -> InMemoryAccounts:
    return InMemoryAccounts({"laurent": "s3cret"})


@pytest.fixture
def revoked() -> InMemoryRevokedSessions:
    return InMemoryRevokedSessions()


@pytest.fixture
def client(clock, tmp_path: Path, accounts, revoked) -> TestClient:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    (tmp_path / "index.html").write_text("<!doctype html>", encoding="utf-8")
    app = create_app(
        repo,
        web_dir=tmp_path,
        accounts=accounts,
        revoked_sessions=revoked,
        secret_key="cle-de-test",
        clock=clock,
    )
    return TestClient(app)


def login(client, password="s3cret"):
    return client.post("/api/connexion", json={"login": "laurent", "password": password})


def test_every_api_route_requires_a_login(client):
    for method, url in [("get", "/api/workspaces"), ("get", "/api/workspaces/doc/pages/accueil"), ("post", "/api/workspaces")]:
        response = getattr(client, method)(url)
        assert response.status_code == 401, url
        assert response.json() == {"detail": "Connexion requise."}


def test_the_front_itself_needs_no_login(client):
    assert client.get("/").status_code == 200


def test_the_browser_checks_the_front_for_a_new_version_on_every_load(client):
    # Sinon, après une mise à jour, le navigateur garde l'ancienne interface.
    assert client.get("/").headers["cache-control"] == "no-cache"


def test_wrong_password_is_refused(client):
    response = login(client, "faux")

    assert response.status_code == 401
    assert response.json()["detail"] == "Identifiant ou mot de passe incorrect."
    assert client.get("/api/workspaces").status_code == 401


def test_login_sets_a_protected_session_cookie_and_opens_the_api(client):
    response = login(client)

    assert response.status_code == 200
    assert response.json() == {"login": "laurent"}
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and f"Max-Age={TWELVE_HOURS}" in cookie
    assert "s3cret" not in cookie
    assert client.get("/api/workspaces").status_code == 200
    assert client.get("/api/session").json() == {"login": "laurent"}


def test_logout_closes_the_session(client):
    login(client)

    assert client.post("/api/deconnexion").status_code == 204
    assert client.get("/api/workspaces").status_code == 401


def test_after_logout_a_copy_of_the_cookie_no_longer_works(client):
    login(client)
    copy = client.cookies.get("wiki_session")

    client.post("/api/deconnexion")
    client.cookies.set("wiki_session", copy)

    assert client.get("/api/workspaces").status_code == 401


def test_logout_closes_only_this_session(client):
    login(client)
    other = client.cookies.get("wiki_session")
    client.cookies.clear()
    login(client)

    client.post("/api/deconnexion")
    client.cookies.set("wiki_session", other)

    assert client.get("/api/workspaces").status_code == 200


def test_deleting_the_account_closes_its_sessions_at_once(client, accounts):
    login(client)

    del accounts._passwords["laurent"]

    assert client.get("/api/workspaces").status_code == 401


def test_changing_the_password_closes_the_sessions_opened_before(client, accounts):
    login(client)

    accounts._passwords["laurent"] = "nouveau"

    assert client.get("/api/workspaces").status_code == 401
    assert client.post("/api/connexion", json={"login": "laurent", "password": "nouveau"}).status_code == 200
    assert client.get("/api/workspaces").status_code == 200


def test_a_tampered_cookie_is_refused(client):
    login(client)
    token = client.cookies.get("wiki_session")
    payload, signature = token.split(".")
    client.cookies.clear()
    client.cookies.set("wiki_session", f"{payload[:-1]}{'A' if payload[-1] != 'A' else 'B'}.{signature}")

    assert client.get("/api/workspaces").status_code == 401


def test_a_cookie_signed_with_another_key_is_refused(client, clock, accounts):
    forged = SessionSigner("autre-cle", TWELVE_HOURS, clock).issue("laurent", accounts.session_stamp("laurent"))
    client.cookies.set("wiki_session", forged)

    assert client.get("/api/workspaces").status_code == 401


def test_the_session_expires_after_twelve_hours(client, clock):
    login(client)

    clock.now += TWELVE_HOURS - 1
    assert client.get("/api/workspaces").status_code == 200
    clock.now += 2
    assert client.get("/api/workspaces").status_code == 401


def test_repeated_failures_slow_down_further_attempts(client, clock):
    for _ in range(5):
        assert login(client, "faux").status_code == 401

    blocked = login(client)
    assert blocked.status_code == 429
    assert "Trop d'essais" in blocked.json()["detail"]

    clock.now += 5 * 60 + 1
    assert login(client).status_code == 200


def test_secure_cookies_when_served_over_https(clock):
    app = create_app(
        InMemoryWorkspaceRepository(),
        accounts=InMemoryAccounts({"laurent": "s3cret"}),
        secret_key="k",
        secure_cookies=True,
        clock=clock,
    )

    assert "Secure" in login(TestClient(app)).headers["set-cookie"]


def test_secure_cookies_whenever_the_request_came_over_https_even_without_the_setting(clock):
    """Oublier le réglage ne fait plus partir le cookie en clair : une connexion reçue en HTTPS (directement, ou par un
    relais qui le dit) donne un cookie réservé au HTTPS."""
    app = create_app(InMemoryWorkspaceRepository(), accounts=InMemoryAccounts({"laurent": "s3cret"}), secret_key="k",
                     clock=clock)

    assert "Secure" in login(TestClient(app, base_url="https://wiki.exemple.ts.net")).headers["set-cookie"]
    assert "Secure" not in login(TestClient(app)).headers["set-cookie"]  # HTTP simple (réseau local) : la connexion marche


class Keys:
    def identify(self, key: str):
        return ApiKey("chatgpt", "doc") if key == "wiki_bonne-cle" else None


KEY = {"Authorization": "Bearer wiki_bonne-cle"}


@pytest.fixture
def keyed(clock) -> TestClient:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("notes", "index", "Notes")
    app = create_app(
        repo, accounts=InMemoryAccounts({"laurent": "s3cret"}), api_keys=Keys(), secret_key="k", clock=clock
    )
    return TestClient(app)


def test_an_api_key_opens_the_api_without_a_session(keyed):
    response = keyed.get("/api/workspaces/doc/tree", headers=KEY)

    assert response.status_code == 200
    assert keyed.get("/api/session", headers=KEY).json() == {"login": "clé chatgpt"}


def test_an_api_key_only_sees_its_workspace(keyed):
    assert [w["name"] for w in keyed.get("/api/workspaces", headers=KEY).json()] == ["doc"]
    assert keyed.get("/api/workspaces/doc", headers=KEY).status_code == 200


@pytest.mark.parametrize(
    "method, url",
    [
        ("get", "/api/workspaces/notes"),
        ("get", "/api/workspaces/notes/tree"),
        ("get", "/api/workspaces/notes/pages/index"),
        ("get", "/api/workspaces/notes/search?q=notes"),
        ("put", "/api/workspaces/notes/source/index"),
        ("delete", "/api/workspaces/notes/pages/index"),
    ],
)
def test_other_workspaces_do_not_exist_for_an_api_key(keyed, method, url):
    response = keyed.request(method, url, headers=KEY, json={"markdown": "x", "version": "v"})

    assert response.status_code == 404
    assert "introuvable" in response.json()["detail"]


def test_an_api_key_cannot_delete_pages_for_good(keyed):
    response = keyed.post("/api/workspaces/doc/trash/purge", json={"ids": ["x"]}, headers=KEY)

    assert response.status_code == 403
    assert "depuis le wiki" in response.json()["detail"]


def test_an_api_key_cannot_create_a_workspace(keyed):
    response = keyed.post("/api/workspaces", json={"name": "nouveau"}, headers=KEY)

    assert response.status_code == 403
    assert keyed.get("/api/workspaces/nouveau", headers=KEY).status_code == 404


def test_a_logged_in_person_sees_every_workspace(keyed):
    login(keyed)

    assert [w["name"] for w in keyed.get("/api/workspaces").json()] == ["doc", "notes"]
    assert keyed.get("/api/workspaces/notes/tree").status_code == 200


@pytest.mark.parametrize("header", ["Bearer wiki_mauvaise", "wiki_bonne-cle", "Basic wiki_bonne-cle", ""])
def test_a_wrong_or_badly_sent_key_is_refused(keyed, header):
    assert keyed.get("/api/workspaces", headers={"Authorization": header}).status_code == 401

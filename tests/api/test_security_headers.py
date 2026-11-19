"""En-têtes de sécurité sur toutes les réponses (pas d'affichage dans un cadre d'un autre site, sources limitées au
wiki), et écritures refusées quand elles viennent d'un autre site (rapport de sécurité, points 6 et 10)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import ApiKey

KEY = {"Authorization": "Bearer wiki_cle"}


class Keys:
    def identify(self, key: str):
        return ApiKey("chatgpt", "doc") if key == "wiki_cle" else None


def app_for(tmp_path: Path, secure: bool = False) -> TestClient:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    (tmp_path / "index.html").write_text("<p>wiki</p>", encoding="utf-8")
    app = create_app(repo, web_dir=tmp_path, accounts=InMemoryAccounts({"laurent": "x"}), api_keys=Keys(),
                     secret_key="k", secure_cookies=secure)
    client = TestClient(app, base_url="https://wiki.exemple.ts.net" if secure else "http://testserver")
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})
    return client


@pytest.mark.parametrize("path", ["/", "/api/workspaces", "/api/connexion-inconnue"])
def test_every_response_carries_the_security_headers(tmp_path, path):
    headers = app_for(tmp_path).get(path).headers

    csp = headers["content-security-policy"]
    for rule in ("default-src 'self'", "frame-ancestors 'none'", "object-src 'none'", "base-uri 'none'"):
        assert rule in csp
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["x-content-type-options"] == "nosniff"
    assert "strict-transport-security" not in headers  # pas en HTTP


def test_over_https_the_browser_is_told_to_stay_on_https(tmp_path):
    assert "max-age=" in app_for(tmp_path, secure=True).get("/").headers["strict-transport-security"]


def test_over_https_without_the_setting_the_browser_is_still_told_to_stay_on_https(tmp_path):
    repo = InMemoryWorkspaceRepository()
    (tmp_path / "index.html").write_text("<p>wiki</p>", encoding="utf-8")
    app = create_app(repo, web_dir=tmp_path, accounts=InMemoryAccounts({}), secret_key="k")

    assert "max-age=" in TestClient(app, base_url="https://wiki.exemple.ts.net").get("/").headers["strict-transport-security"]


def test_a_write_from_another_site_is_refused(tmp_path):
    client = app_for(tmp_path)
    body = {"name": "Notes"}

    assert client.post("/api/workspaces", json=body, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post("/api/workspaces", json=body, headers={"Sec-Fetch-Site": "same-site"}).status_code == 403
    assert client.post("/api/workspaces", json=body, headers={"Origin": "https://ailleurs.example"}).status_code == 403
    assert client.post("/api/deconnexion", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


def test_a_write_from_the_wiki_itself_or_by_an_ai_goes_through(tmp_path):
    client = app_for(tmp_path)

    assert client.post("/api/workspaces", json={"name": "Notes"}, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 201
    assert client.post("/api/workspaces", json={"name": "Autres"}, headers={"Origin": "http://testserver"}).status_code == 201
    client.cookies.clear()
    # Une IA s'identifie par sa clé, pas par un cookie : une requête d'ailleurs ne peut pas s'en servir à son insu.
    assert client.get("/api/workspaces", headers={**KEY, "Sec-Fetch-Site": "cross-site"}).status_code == 200

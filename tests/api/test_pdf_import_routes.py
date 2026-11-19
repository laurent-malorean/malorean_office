"""Import d'un PDF par l'API web, ChatGPT et MCP."""

import io

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import ApiKey, Download, FetchError, ForbiddenAddress
from wiki.application.use_cases import TRANSCRIPT_PENDING, ImportPdf
from wiki.domain.model import PageId

URL = "https://exemple.org/rapport.pdf"
KEY = {"Authorization": "Bearer wiki_cle"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


class Fetcher:
    def fetch(self, url, max_bytes):
        if "interne" in url:
            raise ForbiddenAddress("adresse du réseau local refusée")
        if "absent" in url:
            raise FetchError("site introuvable : absent.exemple")
        if url.endswith(".html"):
            return Download(io.BytesIO(b"<html></html>"), "text/html", "page.html")
        return Download(io.BytesIO(b"%PDF-1.7"), "application/pdf", "rapport.pdf")


class Transcriber:
    def transcribe(self, path):
        return "Le texte."


class Now:
    def run(self, task):
        task()


class Keys:
    def identify(self, key):
        return ApiKey("chatgpt", "doc") if key == "wiki_cle" else None


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.set_chunks("doc", "accueil", ("a",))
    return repo


@pytest.fixture
def client(repo):
    pdf_import = ImportPdf(repo, Fetcher(), Transcriber(), Now(), max_bytes=1000)
    app = create_app(repo, accounts=InMemoryAccounts({"laurent": "x"}), api_keys=Keys(), secret_key="k", pdf_import=pdf_import)
    with TestClient(app) as client:
        client.post("/api/connexion", json={"login": "laurent", "password": "x"})
        yield client


def version(client):
    return client.get("/api/workspaces/doc/pages/accueil").json()["version"]


def test_import_from_the_web_interface(client, repo):
    response = client.post(
        "/api/workspaces/doc/imports/accueil", json={"url": URL, "title": "Rapport", "position": 1, "version": version(client)}
    )

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/rapport", "title": "Rapport"}
    markdown = repo.read_source("doc", PageId.parse("accueil/rapport")).markdown
    assert markdown.startswith("## Raw") and markdown.endswith("## Transcript\n\nLe texte.")


@pytest.mark.parametrize(
    ("url", "status", "message"),
    [
        ("https://exemple.org/page.html", 422, "seulement les PDF"),
        ("http://interne/x.pdf", 422, "réseau local"),
        ("https://absent/x.pdf", 422, "introuvable"),
    ],
)
def test_import_errors_are_explained(client, url, status, message):
    response = client.post(
        "/api/workspaces/doc/imports/accueil", json={"url": url, "title": "Rapport", "position": 1, "version": version(client)}
    )

    assert response.status_code == status
    assert message in response.json()["detail"]


def test_import_by_chatgpt(client, repo):
    client.cookies.clear()  # seulement la clé d'API : le workspace est celui de la clé
    response = client.post("/api/gpt/import-pdf", json={"workspace": "doc", "url": URL, "title": "Rapport"}, headers={**KEY})

    assert response.status_code == 201
    assert response.json()["page"] == "accueil/rapport"


def test_import_by_mcp(client, repo):
    client.cookies.clear()
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "import_pdf", "arguments": {"workspace": "doc", "url": URL, "title": "Rapport", "parent": "accueil"}}}
    response = client.post("/api/mcp", json=body, headers={**MCP_HEADERS, **KEY})

    assert response.status_code == 200
    assert response.json()["result"]["structuredContent"]["page"] == "accueil/rapport"
    assert repo.page_exists("doc", PageId.parse("accueil/rapport"))


def test_without_the_import_feature_the_route_says_so(repo):
    app = create_app(repo, accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k")
    client = TestClient(app)
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})

    response = client.post("/api/workspaces/doc/imports/accueil", json={"url": URL, "title": "R", "position": 0, "version": "v"})

    assert response.status_code == 503

"""Import d'une page web et transcript fourni par une IA : API web, ChatGPT et MCP."""

import io

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import ApiKey, Download, FetchError
from wiki.application.use_cases import ImportPage, ImportPdf
from wiki.domain.model import PageId

KEY = {"Authorization": "Bearer wiki_cle"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


class Fetcher:
    def fetch(self, url, max_bytes):
        if "app" in url:
            return Download(io.BytesIO(b"<div id=root></div>"), "text/html", "app")
        if "prive" in url:
            raise FetchError("le site répond 401", 401)
        return Download(io.BytesIO(b"<html>article</html>"), "text/html", "article")


class Extractor:
    def extract(self, content, url):
        return "" if b"root" in content else "Le contenu de l'article."


class Nothing:
    def transcribe(self, path):
        return ""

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
    pdf = ImportPdf(repo, Fetcher(), Nothing(), Nothing(), max_bytes=1000)
    page_import = ImportPage(repo, Fetcher(), Extractor(), pdf, max_bytes=1000)
    app = create_app(repo, accounts=InMemoryAccounts({"laurent": "x"}), api_keys=Keys(), secret_key="k", page_import=page_import)
    with TestClient(app) as client:
        yield client


def logged_in(client):
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})
    return client


def mcp(client, tool, **arguments):
    arguments.setdefault("workspace", "doc")  # les workspaces sont indépendants : toujours précisé
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    return client.post("/api/mcp", json=body, headers={**MCP_HEADERS, **KEY}).json()["result"]


def test_web_api_import(client, repo):
    client = logged_in(client)
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]

    response = client.post(
        "/api/workspaces/doc/web-imports/accueil",
        json={"url": "https://exemple.org/article", "title": "Article", "position": 1, "version": version},
    )

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/article", "title": "Article", "content_imported": True, "reason": None, "pending": False}


def test_chatgpt_import_says_why_the_content_is_missing(client):
    response = client.post("/api/gpt/import-page", json={"workspace": "doc", "url": "https://exemple.org/app", "title": "App"}, headers=KEY)

    assert response.status_code == 201
    body = response.json()
    assert body["page"] == "accueil/app" and body["content_imported"] is False and "JavaScript" in body["reason"]


def test_chatgpt_gives_its_own_transcript(client, repo):
    client.post("/api/gpt/import-page", json={"workspace": "doc", "url": "https://exemple.org/prive", "title": "Privé"}, headers=KEY)

    response = client.post("/api/gpt/transcript", json={"workspace": "doc", "page": "accueil/prive", "markdown": "Ce que j'ai lu."}, headers=KEY)

    assert response.status_code == 200
    assert "## Transcript\n\nCe que j'ai lu." in repo.read_source("doc", PageId.parse("accueil/prive")).markdown


def test_mcp_import_and_transcript(client, repo):
    result = mcp(client, "import_page", url="https://exemple.org/prive", title="Privé")["structuredContent"]
    assert result["content_imported"] is False and "connexion requise" in result["reason"]

    mcp(client, "set_transcript", page="accueil/prive", markdown="Ce que j'ai lu.")
    read = mcp(client, "read_page", page="accueil/prive")["structuredContent"]
    assert read["properties"]["transcript"] == "ia"


def test_the_ai_is_told_to_use_import_page_then_set_transcript(client):
    params = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params}
    instructions = client.post("/api/mcp", json=body, headers={**MCP_HEADERS, **KEY}).json()["result"]["instructions"]

    assert "import_page" in instructions and "set_transcript" in instructions

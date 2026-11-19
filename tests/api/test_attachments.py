"""Pièces jointes par l'API : envoi du fichier (bloc créé à l'endroit voulu) et lecture, réservée aux connectés."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nA\n\nB\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root) -> TestClient:
    app = create_app(
        FileSystemWorkspaceRepository(root),
        accounts=InMemoryAccounts({"laurent": "x"}),
        secret_key="test",
        max_attachment_bytes=1000,
    )
    client = TestClient(app)
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})
    return client


def version(client) -> str:
    return client.get("/api/workspaces/doc/pages/accueil").json()["version"]


def upload(client, name="rapport annuel.pdf", content=b"%PDF-1.7", position=1, page_version=None):
    params = {"name": name, "position": position, "version": page_version or version(client)}
    return client.post("/api/workspaces/doc/attachments/accueil", params=params, content=content)


def test_upload_creates_the_block_and_the_file_can_be_opened(client, root):
    response = upload(client)

    assert response.status_code == 201
    assert response.json() == {"path": "accueil/rapport annuel.pdf"}
    page = client.get("/api/workspaces/doc/pages/accueil").json()
    assert page["sources"] == ["A", "[rapport annuel.pdf](accueil/rapport%20annuel.pdf)", "B"]
    link = page["blocks"][1]["spans"][0]["link"]
    assert link == {"type": "file", "path": "accueil/rapport annuel.pdf", "exists": True}

    opened = client.get("/api/workspaces/doc/files/accueil/rapport annuel.pdf")
    assert opened.status_code == 200
    assert opened.content == b"%PDF-1.7"
    assert opened.headers["content-type"] == "application/pdf"


def test_opened_files_cannot_run_anything_in_the_wiki(client):
    upload(client, name="piege.html", content=b"<script>alert(1)</script>")

    opened = client.get("/api/workspaces/doc/files/accueil/piege.html")

    assert opened.headers["content-security-policy"] == "sandbox"
    assert opened.headers["x-content-type-options"] == "nosniff"


def test_files_need_a_login(client):
    upload(client)
    client.cookies.clear()

    assert client.get("/api/workspaces/doc/files/accueil/rapport annuel.pdf").status_code == 401


def test_a_file_too_large_is_refused_and_nothing_changes(client, root):
    before = version(client)

    response = upload(client, content=b"x" * 1001)

    assert response.status_code == 413
    assert version(client) == before
    assert not (root / "doc/wiki/accueil").exists()


def test_upload_errors(client):
    assert upload(client, name="page.md").status_code == 422
    assert upload(client, page_version="perimee").status_code == 409
    assert client.get("/api/workspaces/doc/files/accueil/absent.pdf").status_code == 404
    assert client.get("/api/workspaces/doc/files/accueil.md").status_code == 404


def test_a_link_to_a_missing_file_leads_nowhere(client, root):
    (root / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n[x](accueil/absent.pdf)\n", encoding="utf-8")

    link = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"][0]["spans"][0]["link"]

    assert link == {"type": "file", "path": "accueil/absent.pdf", "exists": False}

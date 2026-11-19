from pathlib import Path

from fastapi.testclient import TestClient

from wiki.main import build_app


def test_app_reads_markdown_files_end_to_end(tmp_path: Path):
    (tmp_path / "doc/accueil").mkdir(parents=True)
    (tmp_path / "doc/accueil.md").write_text("---\ntitle: Accueil\n---\nDu **gras**.", encoding="utf-8")
    (tmp_path / "doc/accueil/fille.md").write_text("Texte.", encoding="utf-8")

    client = TestClient(build_app(workspaces_root=tmp_path))
    page = client.get("/api/workspaces/doc/pages/accueil").json()

    assert page["title"] == "Accueil"
    assert page["blocks"][0]["spans"][1] == {"text": "gras", "marks": ["bold"]}
    assert page["children"] == [{"id": "accueil/fille", "title": "fille"}]


def test_web_front_is_served_at_root(tmp_path: Path):
    client = TestClient(build_app(workspaces_root=tmp_path))
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]

"""Cartes mentales dans l'interface web : créer une carte sous une page, l'ouvrir, l'enregistrer."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ROOTS = [
    {"x": 120, "y": 80, "text": "Objectifs", "children": [{"text": "Clients", "children": [{"text": "PME", "children": []}]}]},
    {"x": 640, "y": 300, "text": "Risques", "children": []},
]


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


def without_display(nodes):
    """Les nœuds sans leur mise en forme pour l'affichage (titres et notes en blocs)."""
    return [
        {k: (without_display(v) if k == "children" else v) for k, v in n.items() if k not in ("title_blocks", "note_blocks")}
        for n in nodes
    ]


def create(client):
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]
    return client.post("/api/workspaces/doc/mindmaps/accueil", json={"title": "Lancement produit", "position": 1, "version": version})


def test_create_a_mindmap_under_a_page(root, client):
    response = create(client)

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/lancement-produit", "title": "Lancement produit"}
    page = client.get("/api/workspaces/doc/pages/accueil/lancement-produit").json()
    assert page["mindmap"] is True
    assert client.get("/api/workspaces/doc/pages/accueil").json()["mindmap"] is False
    assert (root / "doc/wiki/accueil/lancement-produit.md").read_text(encoding="utf-8") == (
        "---\ntitle: Lancement produit\ntype: mindmapping\n---\n"
    )


def test_save_then_open_a_mindmap(root, client):
    create(client)
    opened = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()
    assert opened == {"id": "accueil/lancement-produit", "title": "Lancement produit", "version": opened["version"], "roots": []}

    saved = client.put("/api/workspaces/doc/mindmap/accueil/lancement-produit", json={"version": opened["version"], "roots": ROOTS})

    assert saved.status_code == 200
    again = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()
    assert without_display(again["roots"]) == ROOTS and again["version"] == saved.json()["version"]
    assert "- Objectifs\n  - Clients\n    - PME\n- Risques\n" in (root / "doc/wiki/accueil/lancement-produit.md").read_text(encoding="utf-8")


def test_a_stale_version_or_an_empty_node_is_refused(client):
    create(client)
    version = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()["version"]

    stale = client.put("/api/workspaces/doc/mindmap/accueil/lancement-produit", json={"version": "perimee", "roots": ROOTS})
    empty = client.put("/api/workspaces/doc/mindmap/accueil/lancement-produit",
                       json={"version": version, "roots": [{"x": 0, "y": 0, "text": " ", "children": []}]})

    assert stale.status_code == 409
    assert empty.status_code == 422


def test_an_ordinary_page_is_not_a_mindmap_and_a_mindmap_has_no_sub_pages(client):
    create(client)
    version = client.get("/api/workspaces/doc/pages/accueil/lancement-produit").json()["version"]

    ordinary = client.get("/api/workspaces/doc/mindmap/accueil")
    sub_page = client.post("/api/workspaces/doc/children/accueil/lancement-produit", json={"title": "X", "position": 0, "version": version})

    assert ordinary.status_code == 422 and "carte mentale" in ordinary.json()["detail"]
    assert sub_page.status_code == 422 and "sous-pages" in sub_page.json()["detail"]


def test_the_note_of_a_node_is_saved_and_given_as_blocks(client):
    create(client)
    version = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()["version"]
    roots = [{"x": 0, "y": 0, "text": "Objectifs", "note": "- Gagner **10** clients", "children": []}]

    client.put("/api/workspaces/doc/mindmap/accueil/lancement-produit", json={"version": version, "roots": roots})

    root = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()["roots"][0]
    assert root["note"] == "- Gagner **10** clients"
    assert root["note_blocks"] == [
        {"type": "bullet", "spans": [{"text": "Gagner ", "marks": []}, {"text": "10", "marks": ["bold"]}, {"text": " clients", "marks": []}], "children": []},
    ]


def test_the_color_of_a_node_is_saved_and_an_unknown_one_refused(client):
    create(client)
    version = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()["version"]
    roots = [{"x": 0, "y": 0, "text": "Objectifs", "color": "rouge", "children": [{"text": "Clients", "children": []}]}]

    client.put("/api/workspaces/doc/mindmap/accueil/lancement-produit", json={"version": version, "roots": roots})
    opened = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()
    wrong = client.put("/api/workspaces/doc/mindmap/accueil/lancement-produit",
                       json={"version": opened["version"], "roots": [{"x": 0, "y": 0, "text": "A", "color": "fuchsia", "children": []}]})

    assert opened["roots"][0]["color"] == "rouge"
    assert "color" not in opened["roots"][0]["children"][0]
    assert wrong.status_code == 422


def test_the_title_of_a_node_is_given_formatted_with_its_links(client):
    create(client)
    version = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()["version"]
    roots = [{"x": 0, "y": 0, "text": "Voir **l'accueil** : [Accueil](../accueil.md)", "children": []}]

    client.put("/api/workspaces/doc/mindmap/accueil/lancement-produit", json={"version": version, "roots": roots})

    root = client.get("/api/workspaces/doc/mindmap/accueil/lancement-produit").json()["roots"][0]
    assert root["text"] == "Voir **l'accueil** : [Accueil](../accueil.md)"  # le Markdown, pour le modifier
    spans = root["title_blocks"][0]["spans"]
    assert {"text": "l'accueil", "marks": ["bold"]} in spans
    assert spans[-1]["link"] == {"type": "page", "page": "accueil", "exists": True}

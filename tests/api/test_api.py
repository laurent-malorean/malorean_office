import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import InvalidWorkspace
from wiki.domain.model import BulletItem, Callout, CodeBlock, ExternalLink, PageLink, Divider, Heading, Mark, NumberedItem, Page, PageId, Paragraph, Quote, Span, Todo


@pytest.fixture
def repo() -> InMemoryWorkspaceRepository:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("doc", "accueil/architecture", "Architecture")
    repo.add_page("doc", "accueil/architecture/api", "API")
    return repo


@pytest.fixture
def client(repo) -> TestClient:
    return TestClient(create_app(repo))


def test_list_workspaces(client):
    response = client.get("/api/workspaces")

    assert response.status_code == 200
    assert response.json() == [{"name": "doc", "main_page": "accueil"}]


def test_get_workspace(client):
    assert client.get("/api/workspaces/doc").json() == {"name": "doc", "main_page": "accueil"}


def test_unknown_workspace_is_404(client):
    assert client.get("/api/workspaces/inconnu").status_code == 404


def test_invalid_workspace_is_reported(repo, client, monkeypatch):
    def broken(name):
        raise InvalidWorkspace("double : 2 page(s) principale(s) au lieu d'une")

    monkeypatch.setattr(repo, "get_workspace", broken)
    response = client.get("/api/workspaces/double")

    assert response.status_code == 422
    assert "2 page(s) principale(s)" in response.json()["detail"]


def test_get_page_with_breadcrumb_and_children(client):
    response = client.get("/api/workspaces/doc/pages/accueil/architecture")

    assert response.status_code == 200
    assert response.json() == {
        "id": "accueil/architecture",
        "title": "Architecture",
        "blocks": [],
        "breadcrumb": [
            {"id": "accueil", "title": "Accueil"},
            {"id": "accueil/architecture", "title": "Architecture"},
        ],
        "children": [{"id": "accueil/architecture/api", "title": "API"}],
    }


def test_paragraph_block_serialization(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"),
        "Accueil",
        (Paragraph((Span("a "), Span("gras", frozenset({Mark.BOLD, Mark.ITALIC})))),),
    )

    blocks = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"]

    assert blocks == [
        {
            "type": "paragraph",
            "spans": [
                {"text": "a ", "marks": []},
                {"text": "gras", "marks": ["bold", "italic"]},
            ],
        }
    ]


def test_page_tree(client):
    assert client.get("/api/workspaces/doc/tree").json() == {
        "id": "accueil",
        "title": "Accueil",
        "children": [
            {
                "id": "accueil/architecture",
                "title": "Architecture",
                "children": [{"id": "accueil/architecture/api", "title": "API", "children": []}],
            }
        ],
    }


def test_tree_of_unknown_workspace_is_404(client):
    assert client.get("/api/workspaces/inconnu/tree").status_code == 404


def test_unknown_page_is_404(client):
    assert client.get("/api/workspaces/doc/pages/accueil/inconnue").status_code == 404


def test_malformed_page_id_is_404(client):
    assert client.get("/api/workspaces/doc/pages/accueil/.cache").status_code == 404


def test_heading_block_serialization(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"), "Accueil", (Heading(2, (Span("Partie"),)),)
    )

    blocks = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"]

    assert blocks == [{"type": "heading", "level": 2, "spans": [{"text": "Partie", "marks": []}]}]


def test_nested_list_items_serialization(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"),
        "Accueil",
        (BulletItem((Span("parent"),), (NumberedItem((Span("enfant"),)),)),),
    )

    blocks = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"]

    assert blocks == [
        {
            "type": "bullet",
            "spans": [{"text": "parent", "marks": []}],
            "children": [
                {"type": "numbered", "spans": [{"text": "enfant", "marks": []}], "children": []}
            ],
        }
    ]


def test_flat_blocks_serialization(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"),
        "Accueil",
        (Todo(True, (Span("fait"),)), Quote((Span("cité"),)), CodeBlock("x = 1"), Divider()),
    )

    blocks = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"]

    assert blocks == [
        {"type": "todo", "checked": True, "spans": [{"text": "fait", "marks": []}]},
        {"type": "quote", "spans": [{"text": "cité", "marks": []}]},
        {"type": "code", "text": "x = 1"},
        {"type": "divider"},
    ]


def test_callout_serialization(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"), "Accueil", (Callout("tip", (Span("Astuce"),), (Span("corps"),)),)
    )

    blocks = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"]

    assert blocks == [
        {
            "type": "callout",
            "kind": "tip",
            "title": [{"text": "Astuce", "marks": []}],
            "spans": [{"text": "corps", "marks": []}],
        }
    ]


def test_external_link_serialization_and_absent_link_is_omitted(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"),
        "Accueil",
        (Paragraph((Span("voir "), Span("doc", frozenset({Mark.CODE}), ExternalLink("https://x.y")))),),
    )

    spans = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"][0]["spans"]

    assert spans == [
        {"text": "voir ", "marks": []},
        {"text": "doc", "marks": ["code"], "link": {"type": "external", "url": "https://x.y"}},
    ]


def test_page_link_serialization_tells_whether_the_page_exists(repo, client):
    repo.set_blocks(
        "doc",
        "accueil",
        (
            Paragraph(
                (
                    Span("ok", link=PageLink(PageId.parse("accueil/architecture"))),
                    Span("ko", link=PageLink(PageId.parse("accueil/absente"))),
                )
            ),
        ),
    )

    spans = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"][0]["spans"]

    assert [s["link"] for s in spans] == [
        {"type": "page", "page": "accueil/architecture", "exists": True},
        {"type": "page", "page": "accueil/absente", "exists": False},
    ]


def test_search(repo, client):
    response = client.get("/api/workspaces/doc/search", params={"q": "archi"})

    assert response.status_code == 200
    assert response.json() == [{"id": "accueil/architecture", "title": "Architecture", "snippet": ""}]


def test_search_in_unknown_workspace_is_404(client):
    assert client.get("/api/workspaces/inconnu/search", params={"q": "x"}).status_code == 404

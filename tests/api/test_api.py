import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import InvalidWorkspace
from wiki.domain.model import BulletItem, Callout, ColumnMarker, CodeBlock, ExternalLink, PageLink, Divider, Heading, Mark, NumberedItem, Page, PageId, Paragraph, Property, Quote, Span, Table, Todo


@pytest.fixture
def repo() -> InMemoryWorkspaceRepository:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("doc", "accueil/architecture", "Architecture")
    repo.add_page("doc", "accueil/architecture/api", "API")
    return repo


@pytest.fixture
def client(repo) -> TestClient:
    client = TestClient(create_app(repo, accounts=InMemoryAccounts({"laurent": "x"}), secret_key="test"))
    client.post("/api/connexion", json={"login": "laurent", "password": "x"})
    return client


def test_every_workspace_is_read_ahead_at_startup(repo, monkeypatch):
    """Sur un petit serveur, lire toutes les pages prend du temps : c'est fait au lancement, pas au premier clic."""
    import time

    repo.add_page("notes", "index", "Notes")
    read = []
    prepare = repo.prepare
    monkeypatch.setattr(repo, "prepare", lambda ws: read.append(ws) or prepare(ws))

    with TestClient(create_app(repo, accounts=InMemoryAccounts({}), secret_key="test")):
        deadline = time.monotonic() + 2
        while len(read) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)

    assert sorted(read) == ["doc", "notes"]


def test_indexes_are_saved_after_the_read_ahead_and_when_stopping(repo, monkeypatch):
    import time

    saved = []
    monkeypatch.setattr(repo, "save_indexes", lambda: saved.append(1), raising=False)

    with TestClient(create_app(repo, accounts=InMemoryAccounts({}), secret_key="test")):
        deadline = time.monotonic() + 2
        while not saved and time.monotonic() < deadline:
            time.sleep(0.01)
        assert saved == [1]

    assert saved == [1, 1]


def test_a_page_is_downloaded_as_its_markdown_file(client, repo):
    repo.write_file("doc", PageId.parse("accueil/architecture"), "---\ntitle: Architecture\n---\nTexte.\n", repo.read_source("doc", PageId.parse("accueil/architecture")).version)

    response = client.get("/api/workspaces/doc/download/accueil/architecture")

    assert response.status_code == 200
    assert response.text == "---\ntitle: Architecture\n---\nTexte.\n"
    assert response.headers["content-type"] == "text/markdown; charset=utf-8"
    assert response.headers["content-disposition"] == "attachment; filename*=utf-8''architecture.md"


def test_downloading_an_unknown_page_is_404(client):
    assert client.get("/api/workspaces/doc/download/accueil/absente").status_code == 404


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
    page = response.json()
    assert page.pop("version")
    assert page == {
        "id": "accueil/architecture",
        "title": "Architecture",
        "blocks": [],
        "sources": [],
        "breadcrumb": [
            {"id": "accueil", "title": "Accueil"},
            {"id": "accueil/architecture", "title": "Architecture"},
        ],
        "children": [{"id": "accueil/architecture/api", "title": "API"}],
        "unlinked_children": [{"id": "accueil/architecture/api", "title": "API"}],
        "properties": [],
        "mindmap": False,
        "crm": False,
        "crm_person": False,
        "crm_action": False,
        "crm_company": False,
        "transcript_pending": False,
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
        "has_children": True,
        "children": [
            {
                "id": "accueil/architecture",
                "title": "Architecture",
                "has_children": True,
                "children": [{"id": "accueil/architecture/api", "title": "API", "has_children": False, "children": []}],
            }
        ],
    }


def test_page_tree_with_only_the_open_branches(client):
    assert client.get("/api/workspaces/doc/tree", params={"open": "accueil"}).json() == {
        "id": "accueil",
        "title": "Accueil",
        "has_children": True,
        "children": [{"id": "accueil/architecture", "title": "Architecture", "has_children": True, "children": []}],
    }


def test_find_pages_by_title(client):
    assert client.get("/api/workspaces/doc/find", params={"q": "api"}).json() == [
        {"id": "accueil/architecture/api", "title": "API", "path": "Accueil › Architecture"},
    ]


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


def test_column_markers_serialization(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"),
        "Accueil",
        (ColumnMarker("start"), ColumnMarker("column", "Début mois"), ColumnMarker("end")),
    )

    blocks = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"]

    assert blocks == [
        {"type": "columns", "role": "start", "title": ""},
        {"type": "columns", "role": "column", "title": "Début mois"},
        {"type": "columns", "role": "end", "title": ""},
    ]


def test_callout_serialization(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"),
        "Accueil",
        (
            Callout(
                "tip",
                (Span("Astuce"),),
                (Paragraph((Span("corps"),)), Callout("danger", (Span("Danger"),), (), folded=True)),
                folded=False,
            ),
        ),
    )

    blocks = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"]

    assert blocks == [
        {
            "type": "callout",
            "kind": "tip",
            "title": [{"text": "Astuce", "marks": []}],
            "folded": False,
            "blocks": [
                {"type": "paragraph", "spans": [{"text": "corps", "marks": []}]},
                {"type": "callout", "kind": "danger", "title": [{"text": "Danger", "marks": []}], "folded": True, "blocks": []},
            ],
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
    assert response.json() == [{
        "id": "accueil/architecture", "title": "Architecture", "snippet": "",
        "title_parts": [{"text": "Archi", "mark": True}, {"text": "tecture", "mark": False}], "snippet_parts": [],
    }]


def test_search_in_unknown_workspace_is_404(client):
    assert client.get("/api/workspaces/inconnu/search", params={"q": "x"}).status_code == 404


def test_read_and_save_page_source(client):
    source = client.get("/api/workspaces/doc/source/accueil").json()

    saved = client.put("/api/workspaces/doc/source/accueil", json={"markdown": "Texte.", "version": source["version"]})

    assert saved.status_code == 200
    assert saved.json()["markdown"] == "Texte."
    assert saved.json()["version"] != source["version"]


def test_saving_an_outdated_version_is_409(client):
    version = client.get("/api/workspaces/doc/source/accueil").json()["version"]
    client.put("/api/workspaces/doc/source/accueil", json={"markdown": "Premier.", "version": version})

    response = client.put("/api/workspaces/doc/source/accueil", json={"markdown": "Second.", "version": version})

    assert response.status_code == 409
    assert "modifiée" in response.json()["detail"]


def test_source_of_unknown_page_is_404(client):
    assert client.get("/api/workspaces/doc/source/accueil/absente").status_code == 404
    assert client.put("/api/workspaces/doc/source/accueil/absente", json={"markdown": "", "version": ""}).status_code == 404


def test_rename_page(client):
    version = client.get("/api/workspaces/doc/source/accueil/architecture").json()["version"]

    response = client.put("/api/workspaces/doc/title/accueil/architecture", json={"title": "Archi", "version": version})

    assert response.status_code == 200
    assert response.json()["title"] == "Archi"
    assert client.get("/api/workspaces/doc/pages/accueil/architecture").json()["title"] == "Archi"


def test_rename_page_with_empty_title_is_422(client):
    response = client.put("/api/workspaces/doc/title/accueil", json={"title": " ", "version": ""})

    assert response.status_code == 422
    assert "titre" in response.json()["detail"]


def test_create_workspace(client):
    response = client.post("/api/workspaces", json={"name": "Mon projet"})

    assert response.status_code == 201
    assert response.json() == {"name": "mon-projet", "main_page": "mon-projet"}
    assert client.get("/api/workspaces/mon-projet/pages/mon-projet").json()["title"] == "Mon projet"


def test_create_existing_workspace_is_409(client):
    response = client.post("/api/workspaces", json={"name": "Doc"})

    assert response.status_code == 409
    assert "existe déjà" in response.json()["detail"]


def edit(client, action: dict):
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]
    return client.post("/api/workspaces/doc/blocks/accueil", json={**action, "version": version})


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        ({"action": "insert", "position": 1, "markdown": "x"}, ["a", "x", "b"]),
        ({"action": "replace", "position": 0, "markdown": "x"}, ["x", "b"]),
        ({"action": "delete", "position": 0}, ["b"]),
        ({"action": "move", "position": 0, "offset": 1}, ["b", "a"]),
    ],
)
def test_block_editing(repo, client, action, expected):
    repo.set_chunks("doc", "accueil", ("a", "b"))

    response = edit(client, action)

    assert response.status_code == 200
    assert response.json()["sources"] == expected


def test_block_editing_at_an_invalid_position_is_422(repo, client):
    repo.set_chunks("doc", "accueil", ("a",))

    assert edit(client, {"action": "delete", "position": 5}).status_code == 422


def test_block_editing_on_an_outdated_version_is_409(repo, client):
    repo.set_chunks("doc", "accueil", ("a",))
    response = client.post("/api/workspaces/doc/blocks/accueil", json={"action": "delete", "position": 0, "version": "x"})

    assert response.status_code == 409


def test_create_child_page(repo, client):
    repo.set_chunks("doc", "accueil", ("a",))
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]

    response = client.post(
        "/api/workspaces/doc/children/accueil", json={"title": "Fille", "position": 1, "version": version}
    )

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/fille", "title": "Fille"}
    assert client.get("/api/workspaces/doc/pages/accueil").json()["sources"] == ["a", "[Fille](accueil/fille)"]


def test_create_child_page_with_taken_name_is_409(repo, client):
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]

    response = client.post(
        "/api/workspaces/doc/children/accueil", json={"title": "Architecture", "position": 0, "version": version}
    )

    assert response.status_code == 409


def test_delete_list_and_restore(client):
    deleted = client.delete("/api/workspaces/doc/pages/accueil/architecture")

    assert deleted.status_code == 200
    entry = deleted.json()
    assert (entry["title"], entry["original"], entry["pages"]) == ("Architecture", "accueil/architecture", 2)
    assert client.get("/api/workspaces/doc/pages/accueil/architecture").status_code == 404
    assert client.get("/api/workspaces/doc/trash").json() == [entry]

    restored = client.post(f"/api/workspaces/doc/trash/{entry['id']}/restore")

    assert restored.status_code == 200
    assert restored.json() == {"id": "accueil/architecture", "title": "Architecture"}
    assert client.get("/api/workspaces/doc/trash").json() == []


def test_deleting_the_main_page_is_422(client):
    response = client.delete("/api/workspaces/doc/pages/accueil")

    assert response.status_code == 422
    assert "principale" in response.json()["detail"]


def test_restoring_an_unknown_entry_is_404(client):
    assert client.post("/api/workspaces/doc/trash/inconnue/restore").status_code == 404


def test_pages_are_deleted_for_good_from_the_trash(client):
    entry = client.delete("/api/workspaces/doc/pages/accueil/architecture").json()

    unknown = client.post("/api/workspaces/doc/trash/purge", json={"ids": [entry["id"], "inconnue"]})
    assert unknown.status_code == 404
    assert len(client.get("/api/workspaces/doc/trash").json()) == 1

    response = client.post("/api/workspaces/doc/trash/purge", json={"ids": [entry["id"]]})

    assert response.status_code == 204
    assert client.get("/api/workspaces/doc/trash").json() == []


def test_replace_several_blocks_through_the_api(repo, client):
    repo.set_chunks("doc", "accueil", ("- a", "- b", "c"))

    response = edit(client, {"action": "replace", "position": 0, "count": 2, "markdown": "- a\n  - b"})

    assert response.json()["sources"] == ["- a\n  - b", "c"]


def test_backlinks(repo, client):
    repo.set_blocks("doc", "accueil", (Paragraph((Span("x", link=PageLink(PageId.parse("accueil/architecture"))),)),))

    response = client.get("/api/workspaces/doc/backlinks/accueil/architecture")

    assert response.json() == [{"id": "accueil", "title": "Accueil"}]


def test_link_markdown(client):
    response = client.get("/api/workspaces/doc/link/accueil", params={"target": "accueil/architecture/api"})

    assert response.json() == {"markdown": "[API](accueil/architecture/api)"}


def test_link_markdown_to_unknown_page_is_404(client):
    assert client.get("/api/workspaces/doc/link/accueil", params={"target": "accueil/absente"}).status_code == 404


# --- Propriétés ---


def page_json(client, page="accueil"):
    return client.get(f"/api/workspaces/doc/pages/{page}").json()


def test_page_carries_its_properties(repo, client):
    repo.set_properties("doc", "accueil", (Property("source", "https://a.b"), Property("tags", "x", editable=False)))

    assert page_json(client)["properties"] == [
        {"name": "source", "value": "https://a.b", "editable": True},
        {"name": "tags", "value": "x", "editable": False},
    ]


def test_set_change_and_remove_a_property(client):
    url = "/api/workspaces/doc/properties/accueil"

    response = client.put(url, json={"name": "source", "value": "https://a.b", "version": page_json(client)["version"]})
    assert response.status_code == 200
    assert response.json()["properties"] == [{"name": "source", "value": "https://a.b", "editable": True}]
    assert response.json()["version"] == page_json(client)["version"]

    client.put(url, json={"name": "source", "value": None, "version": page_json(client)["version"]})
    assert page_json(client)["properties"] == []


def test_property_errors_are_explained(repo, client):
    url = "/api/workspaces/doc/properties/accueil"
    version = page_json(client)["version"]

    assert client.put(url, json={"name": "title", "value": "x", "version": version}).status_code == 422
    assert client.put(url, json={"name": "absente", "value": None, "version": version}).status_code == 404
    assert client.put(url, json={"name": "source", "value": "x", "version": "perimee"}).status_code == 409


def test_a_branch_of_the_sidebar_tree(client):
    assert client.get("/api/workspaces/doc/branch/accueil").json() == {
        "id": "accueil",
        "title": "Accueil",
        # Architecture a une sous-page (API), qui n'en a pas : rien à déplier sous Architecture.
        "children": [{"id": "accueil/architecture", "title": "Architecture", "has_children": False}],
    }
    assert client.get("/api/workspaces/doc/branch/accueil/architecture").json()["children"] == []
    assert client.get("/api/workspaces/doc/branch/accueil/inconnue").status_code == 404


def test_the_rules_shared_with_the_interface(client):
    """L'interface lit ces listes au lieu de les recopier."""
    from wiki.domain.model import CALLOUT_KINDS, CANVAS_COLORS

    assert client.get("/api/config").json() == {"colors": list(CANVAS_COLORS), "callout_kinds": list(CALLOUT_KINDS)}


def test_search_results_come_with_the_words_found_marked(client, repo):
    repo.add_page("doc", "accueil/ete", "Été", "Un été brûlant.")

    found = next(r for r in client.get("/api/workspaces/doc/search", params={"q": "ete"}).json() if r["id"] == "accueil/ete")

    assert found["title_parts"] == [{"text": "Été", "mark": True}]
    assert {"text": "été", "mark": True} in found["snippet_parts"]


def test_a_page_says_when_its_transcript_is_still_coming(client, repo):
    from wiki.application.imports import TRANSCRIPT_PENDING

    repo.add_page("doc", "accueil/rapport", "Rapport")
    repo.set_chunks("doc", "accueil/rapport", ("## Transcript", TRANSCRIPT_PENDING))

    assert client.get("/api/workspaces/doc/pages/accueil/rapport").json()["transcript_pending"] is True
    assert client.get("/api/workspaces/doc/pages/accueil").json()["transcript_pending"] is False


def test_table_serialization(repo, client):
    repo._pages[("doc", PageId.parse("accueil"))] = Page(
        PageId.parse("accueil"),
        "Accueil",
        (Table(header=((Span("Nom"),), (Span("Prix"),)), rows=(((Span("Pomme", frozenset({Mark.BOLD})),), (Span("2"),)),), aligns=("left", "")),),
    )

    blocks = client.get("/api/workspaces/doc/pages/accueil").json()["blocks"]

    assert blocks == [
        {
            "type": "table",
            "header": [[{"text": "Nom", "marks": []}], [{"text": "Prix", "marks": []}]],
            "rows": [[[{"text": "Pomme", "marks": ["bold"]}], [{"text": "2", "marks": []}]]],
            "aligns": ["left", ""],
        }
    ]

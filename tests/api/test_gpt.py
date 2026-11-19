"""Routes destinées à un GPT de ChatGPT (Actions) : simples, décrites pour une IA, protégées par clé d'API."""

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import ApiKey
from wiki.domain.model import PageId

KEY = {"Authorization": "Bearer wiki_cle"}
WRITES = {
    "createPage", "appendToPage", "replacePage", "setPageProperty", "importPdf", "importPage", "setTranscript", "movePage",
    "replaceSection", "renamePage", "restorePage",
    "createMindMap", "addMindMapNode", "updateMindMapNode", "moveMindMapNode", "deleteMindMapNode",
}


class Keys:
    def identify(self, key: str):
        return ApiKey("chatgpt", "doc") if key == "wiki_cle" else None


@pytest.fixture
def repo() -> InMemoryWorkspaceRepository:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("doc", "accueil/architecture", "Architecture", "Les couches du système.")
    repo.add_page("notes", "index", "Notes")
    repo.add_page("notes", "index/archi", "Notes d'architecture")
    return repo


@pytest.fixture
def client(repo) -> TestClient:
    app = create_app(
        repo,
        accounts=InMemoryAccounts({"laurent": "s3cret"}),
        api_keys=Keys(),
        secret_key="k",
        public_url="https://wiki.exemple.ts.net",
    )
    return TestClient(app)


def test_the_schema_for_chatgpt_is_public_and_points_to_the_public_address(client):
    schema = client.get("/api/gpt/openapi.json").json()

    assert schema["servers"] == [{"url": "https://wiki.exemple.ts.net/api/gpt"}]
    operations = {op["operationId"]: op for path in schema["paths"].values() for op in path.values()}
    assert set(operations) == {"listWorkspaces", "searchPages", "getPageTree", "readPage", "trashPage", "readMindMap"} | WRITES
    assert all(op.get("description") for op in operations.values())
    # Les écritures peuvent être « toujours autorisées » dans ChatGPT ; la mise à la corbeille se confirme à chaque fois.
    assert all(operations[name]["x-openai-isConsequential"] is False for name in WRITES)
    assert operations["trashPage"]["x-openai-isConsequential"] is True


def test_everything_else_requires_the_key(client):
    assert client.get("/api/gpt/workspaces").status_code == 401
    assert client.get("/api/gpt/workspaces", headers=KEY).status_code == 200


def test_list_workspaces_shows_only_the_workspace_of_the_key(client):
    assert client.get("/api/gpt/workspaces", headers=KEY).json() == [
        {"workspace": "doc", "main_page": "accueil", "title": "Accueil"},
    ]


def test_search_stays_in_the_workspace_of_the_key(client):
    found = client.get("/api/gpt/search", params={"q": "archi", "workspace": "doc"}, headers=KEY).json()
    assert [(r["workspace"], r["page"], r["title"]) for r in found] == [
        ("doc", "accueil/architecture", "Architecture"),
    ]
    assert client.get("/api/gpt/search", params={"q": "archi", "workspace": "notes"}, headers=KEY).status_code == 404


@pytest.mark.parametrize(
    "url, params", [("/api/gpt/tree", {}), ("/api/gpt/page", {"page": "accueil"}), ("/api/gpt/search", {"q": "archi"})]
)
def test_the_workspace_must_always_be_given(client, url, params):
    """Les workspaces sont indépendants : l'IA dit toujours dans lequel elle travaille."""
    assert client.get(url, params=params, headers=KEY).status_code == 422


@pytest.mark.parametrize(
    "method, url, params, body",
    [
        ("get", "/api/gpt/tree", {"workspace": "notes"}, None),
        ("get", "/api/gpt/page", {"workspace": "notes", "page": "index"}, None),
        ("post", "/api/gpt/pages", None, {"workspace": "notes", "parent": "index", "title": "T"}),
        ("post", "/api/gpt/append", None, {"workspace": "notes", "page": "index", "markdown": "x"}),
        ("put", "/api/gpt/page", None, {"workspace": "notes", "page": "index", "markdown": "x", "version": "v"}),
    ],
)
def test_other_workspaces_do_not_exist_for_the_key(repo, client, method, url, params, body):
    response = client.request(method, url, params=params, json=body, headers=KEY)

    assert response.status_code == 404
    assert "introuvable" in response.json()["detail"]
    assert repo.get_page("notes", PageId.parse("index")).block_sources == ()


def test_a_logged_in_person_sees_every_workspace_but_must_name_it(client):
    client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})

    assert [w["workspace"] for w in client.get("/api/gpt/workspaces").json()] == ["doc", "notes"]
    found = client.get("/api/gpt/search", params={"q": "archi", "workspace": "notes"}).json()
    assert [r["workspace"] for r in found] == ["notes"]
    assert client.get("/api/gpt/tree", params={"workspace": "notes"}).status_code == 200
    assert client.get("/api/gpt/tree").status_code == 422


def test_page_tree_gives_a_page_and_its_subpages_one_level_at_a_time(repo, client):
    """Sur un gros wiki, l'arborescence entière serait énorme : l'IA descend d'un niveau à la fois."""
    repo.add_page("doc", "accueil/architecture/api", "API")

    assert client.get("/api/gpt/tree", params={"workspace": "doc"}, headers=KEY).json() == {
        "workspace": "doc",
        "pages": [
            {"page": "accueil", "title": "Accueil", "depth": 0, "has_children": True},
            {"page": "accueil/architecture", "title": "Architecture", "depth": 1, "has_children": True},
        ],
    }
    assert client.get("/api/gpt/tree", params={"workspace": "doc", "page": "accueil/architecture"}, headers=KEY).json() == {
        "workspace": "doc",
        "pages": [
            {"page": "accueil/architecture", "title": "Architecture", "depth": 1, "has_children": True},
            {"page": "accueil/architecture/api", "title": "API", "depth": 2, "has_children": False},
        ],
    }


def test_read_page_gives_its_markdown_path_and_children(repo, client):
    repo._sources[("doc", PageId.parse("accueil/architecture"))] = "Les couches du système."

    page = client.get("/api/gpt/page", params={"workspace": "doc", "page": "accueil/architecture"}, headers=KEY).json()

    assert page["title"] == "Architecture"
    assert page["markdown"] == "Les couches du système."
    assert page["path"] == ["Accueil", "Architecture"]
    assert page["children"] == []
    assert page["version"]


def test_create_page_with_content(repo, client):
    response = client.post(
        "/api/gpt/pages",
        json={"workspace": "doc", "parent": "accueil", "title": "Python 3.14", "markdown": "## Nouveautés\\n\\n- a"},
        headers=KEY,
    )

    assert response.status_code == 201
    assert response.json() == {
        "workspace": "doc", "page": "accueil/python-3-14", "title": "Python 3.14", "fixed_links": [], "broken_links": []
    }
    assert repo.read_source("doc", PageId.parse("accueil/python-3-14")).markdown == "## Nouveautés\\n\\n- a"
    assert repo.read_source("doc", PageId.parse("accueil")).markdown.endswith("[Python 3.14](accueil/python-3-14)")


def test_append_to_page(repo, client):
    repo.set_chunks("doc", "accueil", ("a",))

    response = client.post("/api/gpt/append", json={"workspace": "doc", "page": "accueil", "markdown": "b"}, headers=KEY)

    assert response.status_code == 200
    assert repo.get_page("doc", PageId.parse("accueil")).block_sources == ("a", "b")


def test_replace_page_checks_the_version(client):
    page = client.get("/api/gpt/page", params={"workspace": "doc", "page": "accueil"}, headers=KEY).json()
    body = {"workspace": "doc", "page": "accueil", "markdown": "Nouveau.", "version": page["version"]}

    assert client.put("/api/gpt/page", json=body, headers=KEY).status_code == 200
    assert client.put("/api/gpt/page", json=body, headers=KEY).status_code == 409


def test_errors_are_explained(client):
    response = client.get("/api/gpt/page", params={"workspace": "doc", "page": "accueil/absente"}, headers=KEY)

    assert response.status_code == 404
    assert "introuvable" in response.json()["detail"]


def test_create_a_page_with_its_source_then_read_it(client):
    body = {"workspace": "doc", "parent": "accueil", "title": "Python 3.14", "markdown": "Résumé.", "properties": {"source": "https://python.org"}}
    page = client.post("/api/gpt/pages", json=body, headers=KEY).json()["page"]

    read = client.get("/api/gpt/page", params={"workspace": "doc", "page": page}, headers=KEY).json()

    assert read["properties"] == {"source": "https://python.org"}


def test_set_then_remove_a_page_property(client):
    body = {"workspace": "doc", "page": "accueil", "name": "source", "value": "https://a.b"}
    assert client.post("/api/gpt/property", json=body, headers=KEY).status_code == 200
    assert client.get("/api/gpt/page", params={"workspace": "doc", "page": "accueil"}, headers=KEY).json()["properties"] == {
        "source": "https://a.b"
    }

    client.post("/api/gpt/property", json={**body, "value": None}, headers=KEY)
    assert client.get("/api/gpt/page", params={"workspace": "doc", "page": "accueil"}, headers=KEY).json()["properties"] == {}


def test_property_of_another_workspace_does_not_exist(client):
    body = {"workspace": "notes", "page": "index", "name": "source", "value": "x"}
    assert client.post("/api/gpt/property", json=body, headers=KEY).status_code == 404


def test_writes_fix_links_and_report_broken_ones(repo, client):
    # Stockage de test : « /accueil » tient lieu de lien mal écrit, que le wiki corrige.
    links = "[Accueil](/accueil) [Absente](accueil/absente)"
    report = {"fixed_links": [{"written": "/accueil", "fixed": "accueil"}], "broken_links": ["accueil/absente"]}

    created = client.post("/api/gpt/pages", json={"workspace": "doc", "parent": "accueil", "title": "Livre", "markdown": links}, headers=KEY).json()
    appended = client.post("/api/gpt/append", json={"workspace": "doc", "page": "accueil", "markdown": links}, headers=KEY).json()
    version = client.get("/api/gpt/page", params={"workspace": "doc", "page": "accueil"}, headers=KEY).json()["version"]
    replaced = client.put("/api/gpt/page", json={"workspace": "doc", "page": "accueil", "markdown": links, "version": version}, headers=KEY).json()

    for result in (created, appended, replaced):
        assert {k: result[k] for k in report} == report


def test_create_a_page_under_a_heading_of_its_parent(repo, client):
    repo.set_chunks("doc", "accueil", ("## FR", "a", "## EN"))
    body = {"workspace": "doc", "parent": "accueil", "title": "Texte", "section": "FR"}

    assert client.post("/api/gpt/pages", json=body, headers=KEY).status_code == 201
    missing = client.post("/api/gpt/pages", json={**body, "title": "Autre", "section": "JP"}, headers=KEY)

    assert repo.get_page("doc", PageId.parse("accueil")).block_sources == ("## FR", "a", "[Texte](accueil/texte)", "## EN")
    assert missing.status_code == 422
    assert "JP" in missing.json()["detail"]


def test_reading_a_page_reports_links_to_fix_and_unlinked_sub_pages(repo, client):
    repo.add_page("doc", "accueil/tomy", "TOmy")
    repo.set_chunks("doc", "accueil", ("[Accueil](/accueil) [Absente](accueil/absente)",))

    page = client.get("/api/gpt/page", params={"workspace": "doc", "page": "accueil"}, headers=KEY).json()

    assert page["links_to_fix"] == [{"written": "/accueil", "fixed": "accueil"}]
    assert page["broken_links"] == ["accueil/absente"]
    assert {"page": "accueil/tomy", "title": "TOmy"} in page["unlinked_children"]


def test_replace_one_section_and_append_under_a_heading(repo, client):
    repo.set_chunks("doc", "accueil", ("## FR", "Ancien.", "## EN", "Old."))

    replaced = client.post("/api/gpt/section", json={"workspace": "doc", "page": "accueil", "section": "FR", "markdown": "Nouveau."}, headers=KEY)
    client.post("/api/gpt/append", json={"workspace": "doc", "page": "accueil", "section": "EN", "markdown": "More."}, headers=KEY)

    assert replaced.status_code == 200 and replaced.json()["removed_blocks"] == ["Ancien."]
    assert repo.get_page("doc", PageId.parse("accueil")).block_sources == ("## FR", "Nouveau.", "## EN", "Old.", "More.")


def test_rename_trash_and_restore_a_page(repo, client):
    repo.add_page("doc", "accueil/notes", "Notes")

    renamed = client.post("/api/gpt/rename", json={"workspace": "doc", "page": "accueil/notes", "title": "Carnet"}, headers=KEY)
    trashed = client.post("/api/gpt/trash", json={"workspace": "doc", "page": "accueil/notes"}, headers=KEY)
    gone = repo.page_exists("doc", PageId.parse("accueil/notes"))
    restored = client.post("/api/gpt/restore", json={"workspace": "doc", "trash_id": trashed.json()["trash_id"]}, headers=KEY)

    assert renamed.json()["title"] == "Carnet"
    assert trashed.json()["title"] == "Carnet" and not gone
    assert restored.json()["page"] == "accueil/notes"
    assert repo.page_exists("doc", PageId.parse("accueil/notes"))

"""Serveur MCP (plugin ChatGPT, Claude…) : mêmes opérations que le GPT, protégées par clé d'API."""

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.application.ports import ApiKey
from wiki.domain.model import PageId

KEY = {"Authorization": "Bearer wiki_cle"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


class Keys:
    def identify(self, key: str):
        return ApiKey("chatgpt", "doc") if key == "wiki_cle" else None


@pytest.fixture
def repo() -> InMemoryWorkspaceRepository:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("doc", "accueil/architecture", "Architecture", "Les couches du système.")
    repo.add_page("notes", "index", "Notes")
    return repo


@pytest.fixture
def client(repo):
    app = create_app(repo, accounts=InMemoryAccounts({"laurent": "s3cret"}), api_keys=Keys(), secret_key="k")
    with TestClient(app) as client:  # démarre le gestionnaire de sessions MCP
        yield client


def rpc(client, method, params=None, path="/api/mcp", headers=KEY):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return client.post(path, json=body, headers={**MCP_HEADERS, **headers})


def call(client, tool, path="/api/mcp", headers=KEY, **arguments):
    if tool != "list_workspaces":
        arguments.setdefault("workspace", "doc")  # les workspaces sont indépendants : toujours précisé
    response = rpc(client, "tools/call", {"name": tool, "arguments": arguments}, path, headers)
    assert response.status_code == 200, response.text
    return response.json()["result"]


def test_without_key_mcp_is_refused(client):
    assert rpc(client, "tools/list", headers={}).status_code == 401
    assert rpc(client, "tools/list", headers={"Authorization": "Bearer wiki_faux"}).status_code == 401
    assert rpc(client, "tools/list", path="/api/mcp/wiki_faux", headers={}).status_code == 401


def test_initialize_announces_the_wiki(client):
    params = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}
    result = rpc(client, "initialize", params).json()["result"]
    assert result["serverInfo"]["name"] == "Wiki"
    assert "search_pages" in result["instructions"]


def test_every_tool_on_pages_requires_the_workspace(client):
    """Les workspaces sont indépendants : l'IA dit toujours dans lequel elle travaille."""
    tools = {t["name"]: t for t in rpc(client, "tools/list").json()["result"]["tools"]}

    assert [name for name, t in tools.items() if "workspace" not in t["inputSchema"].get("required", [])] == ["list_workspaces"]
    assert "default" not in str(tools["list_workspaces"]["outputSchema"])


def test_search_without_workspace_is_refused(client):
    result = rpc(client, "tools/call", {"name": "search_pages", "arguments": {"query": "archi"}}).json()["result"]

    assert result["isError"] is True


def test_lists_the_tools_with_read_and_write_hints(client):
    tools = {t["name"]: t for t in rpc(client, "tools/list").json()["result"]["tools"]}
    assert set(tools) == {
        "search_pages", "get_page_tree", "read_page", "create_page", "append_to_page", "replace_page", "set_page_property",
        "set_transcript", "move_page", "replace_section", "rename_page", "delete_page", "restore_page", "list_workspaces",
        "read_mindmap", "create_mindmap", "add_mindmap_node", "update_mindmap_node", "move_mindmap_node", "delete_mindmap_node",
        "create_kanban", "read_kanban", "add_kanban_card", "update_kanban_card", "move_kanban_card",
        "create_crm", "read_crm", "read_crm_person", "read_crm_company", "create_crm_company", "create_crm_person",
        "change_crm_company", "add_crm_action", "update_crm_action",
    }
    assert tools["read_page"]["annotations"]["readOnlyHint"] is True
    assert tools["replace_page"]["annotations"]["destructiveHint"] is True
    assert tools["delete_page"]["annotations"]["destructiveHint"] is True
    assert tools["read_mindmap"]["annotations"]["readOnlyHint"] is True
    assert tools["read_kanban"]["annotations"]["readOnlyHint"] is True
    assert tools["delete_mindmap_node"]["annotations"]["destructiveHint"] is True
    assert tools["read_crm"]["annotations"]["readOnlyHint"] is True
    assert tools["update_crm_action"]["annotations"]["destructiveHint"] is False
    assert "ctx" not in tools["read_page"]["inputSchema"]["properties"]


def test_key_in_the_address_replaces_the_header(client):
    result = call(client, "get_page_tree", path="/api/mcp/wiki_cle", headers={})
    assert [p["page"] for p in result["structuredContent"]["pages"]] == ["accueil", "accueil/architecture"]


def test_page_tree_goes_down_one_level_at_a_time(repo, client):
    repo.add_page("doc", "accueil/architecture/api", "API")

    result = call(client, "get_page_tree", page="accueil/architecture")["structuredContent"]["pages"]

    assert [(p["page"], p["has_children"]) for p in result] == [("accueil/architecture", True), ("accueil/architecture/api", False)]


def test_reads_and_searches_the_key_workspace(client):
    page = call(client, "read_page", page="accueil/architecture")["structuredContent"]
    assert page["title"] == "Architecture"
    assert page["path"] == ["Accueil", "Architecture"]
    assert page["version"]
    found = call(client, "search_pages", query="couches")["structuredContent"]["result"]
    assert [(r["workspace"], r["page"]) for r in found] == [("doc", "accueil/architecture")]


def test_other_workspaces_do_not_exist_for_the_key(client):
    result = call(client, "get_page_tree", workspace="notes")
    assert result["isError"] is True
    assert "introuvable : notes" in result["content"][0]["text"]


def test_unknown_page_is_a_readable_error(client):
    result = call(client, "read_page", page="accueil/absente")
    assert result["isError"] is True
    assert "introuvable" in result["content"][0]["text"]


def test_creates_appends_and_replaces(client, repo):
    created = call(client, "create_page", parent="accueil", title="Nouvelle", markdown="Bonjour.")["structuredContent"]
    page_id = PageId.parse(created["page"])
    assert repo.read_source("doc", page_id).markdown == "Bonjour."

    call(client, "append_to_page", page=created["page"], markdown="Suite.")
    assert "Suite." in repo.read_source("doc", page_id).markdown

    version = call(client, "read_page", page=created["page"])["structuredContent"]["version"]
    call(client, "replace_page", page=created["page"], markdown="Tout neuf.", version=version)
    assert repo.read_source("doc", page_id).markdown == "Tout neuf."


def test_replace_with_an_old_version_is_refused(client):
    result = call(client, "replace_page", page="accueil", markdown="x", version="ancienne")
    assert result["isError"] is True
    assert "modifiée entre-temps" in result["content"][0]["text"]


def test_logged_in_person_works_in_the_workspace_named(client):
    client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})

    tree = call(client, "get_page_tree", headers={}, workspace="notes")["structuredContent"]

    assert tree["workspace"] == "notes"


def test_create_with_a_source_and_change_a_property(client, repo):
    created = call(client, "create_page", parent="accueil", title="Python", markdown="x",
                   properties={"source": "https://python.org"})["structuredContent"]
    read = call(client, "read_page", page=created["page"])["structuredContent"]
    assert read["properties"] == {"source": "https://python.org"}

    call(client, "set_page_property", page=created["page"], name="source", value="https://docs.python.org")
    read = call(client, "read_page", page=created["page"])["structuredContent"]
    assert read["properties"] == {"source": "https://docs.python.org"}


def test_the_ai_is_told_to_import_an_address_rather_than_link_it(client):
    params = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}
    instructions = rpc(client, "initialize", params).json()["result"]["instructions"]
    tools = {t["name"]: t for t in rpc(client, "tools/list").json()["result"]["tools"]}

    assert "import_page" in instructions
    assert "import_page" in tools["create_page"]["description"]


# Stockage de test : « /accueil/architecture » tient lieu de lien mal écrit, que le wiki corrige.
LINKS = "[Archi](/accueil/architecture) [Absente](accueil/absente)"
LINK_REPORT = {
    "fixed_links": [{"written": "/accueil/architecture", "fixed": "accueil/architecture"}],
    "broken_links": ["accueil/absente"],
}


def test_writes_fix_links_and_report_broken_ones(client, repo):
    created = call(client, "create_page", parent="accueil", title="Livre", markdown=LINKS)["structuredContent"]
    appended = call(client, "append_to_page", page="accueil", markdown=LINKS)["structuredContent"]
    version = call(client, "read_page", page="accueil")["structuredContent"]["version"]
    replaced = call(client, "replace_page", page="accueil", markdown=LINKS, version=version)["structuredContent"]

    for result in (created, appended, replaced):
        assert {k: result[k] for k in LINK_REPORT} == LINK_REPORT
    assert repo.read_source("doc", PageId.parse("accueil")).markdown == "[Archi](accueil/architecture) [Absente](accueil/absente)"


def test_create_a_page_under_a_heading_of_its_parent(client, repo):
    repo.set_chunks("doc", "accueil", ("## FR", "a", "## EN"))

    call(client, "create_page", parent="accueil", title="Texte", section="FR")
    missing = call(client, "create_page", parent="accueil", title="Autre", section="JP")

    assert repo.get_page("doc", PageId.parse("accueil")).block_sources == ("## FR", "a", "[Texte](accueil/texte)", "## EN")
    assert missing["isError"] is True
    assert "JP" in missing["content"][0]["text"]


def test_reading_a_page_reports_links_to_fix_and_unlinked_sub_pages(client, repo):
    repo.add_page("doc", "accueil/tomy", "TOmy")
    repo.set_chunks("doc", "accueil", (LINKS,))

    page = call(client, "read_page", page="accueil")["structuredContent"]

    assert page["links_to_fix"] == [{"written": "/accueil/architecture", "fixed": "accueil/architecture"}]
    assert page["broken_links"] == ["accueil/absente"]
    assert {"page": "accueil/tomy", "title": "TOmy"} in page["unlinked_children"]


# --- Modifier une section, ajouter sous un titre, ce qu'une réécriture fait perdre ---


def test_replace_one_section_and_append_under_a_heading(client, repo):
    repo.set_chunks("doc", "accueil", ("Intro.", "## FR", "Ancien.", "## EN", "Old."))

    replaced = call(client, "replace_section", page="accueil", section="FR", markdown="Nouveau.")["structuredContent"]
    call(client, "append_to_page", page="accueil", section="EN", markdown="More.")
    missing = call(client, "replace_section", page="accueil", section="JP", markdown="x")

    assert repo.get_page("doc", PageId.parse("accueil")).block_sources == (
        "Intro.", "## FR", "Nouveau.", "## EN", "Old.", "More.",
    )
    assert replaced["removed_blocks"] == ["Ancien."]
    assert missing["isError"] is True and "JP" in missing["content"][0]["text"]


def test_a_rewrite_says_what_it_removed_and_which_sub_pages_it_unlinked(client, repo):
    repo.set_chunks("doc", "accueil", ("Intro.", "[Archi](accueil/architecture)"))
    version = call(client, "read_page", page="accueil")["structuredContent"]["version"]

    result = call(client, "replace_page", page="accueil", markdown="Intro.", version=version)["structuredContent"]

    assert result["removed_blocks"] == ["[Archi](accueil/architecture)"]
    assert result["unlinked_children"] == [{"page": "accueil/architecture", "title": "Architecture"}]


# --- Renommer, mettre à la corbeille, restaurer ---


def test_rename_a_page(client, repo):
    renamed = call(client, "rename_page", page="accueil/architecture", title="Les couches")["structuredContent"]

    assert renamed == {"workspace": "doc", "page": "accueil/architecture", "title": "Les couches"}
    assert repo.get_page("doc", PageId.parse("accueil/architecture")).title == "Les couches"


def test_trash_then_restore_a_page(client, repo):
    trashed = call(client, "delete_page", page="accueil/architecture")["structuredContent"]

    assert not repo.page_exists("doc", PageId.parse("accueil/architecture"))
    assert trashed["title"] == "Architecture" and trashed["pages"] == 1
    restored = call(client, "restore_page", trash_id=trashed["trash_id"])["structuredContent"]
    assert restored["page"] == "accueil/architecture"
    assert repo.page_exists("doc", PageId.parse("accueil/architecture"))


def test_the_main_page_cannot_be_trashed(client):
    result = call(client, "delete_page", page="accueil")

    assert result["isError"] is True and "principale" in result["content"][0]["text"]


def test_reading_a_mindmap_says_it_is_one(client, repo):
    from wiki.domain.model import Property

    repo.set_properties("doc", "accueil/architecture", (Property("type", "mindmapping"),))

    assert call(client, "read_page", page="accueil/architecture")["structuredContent"]["mindmap"] is True
    assert call(client, "read_page", page="accueil")["structuredContent"]["mindmap"] is False


def test_reading_a_kanban_says_it_is_one(client, repo):
    from wiki.domain.model import Property

    repo.set_properties("doc", "accueil/architecture", (Property("type", "kanban"),))

    assert call(client, "read_page", page="accueil/architecture")["structuredContent"]["kanban"] is True
    assert call(client, "read_page", page="accueil")["structuredContent"]["kanban"] is False


def test_the_former_chatgpt_api_is_gone(client):
    """Seul le serveur MCP sert les IA : l'ancienne API du GPT (Actions) n'existe plus, même avec une clé."""
    assert client.get("/api/gpt/openapi.json").status_code == 401
    assert client.get("/api/gpt/workspaces", headers=KEY).status_code == 404
    assert client.post("/api/gpt/append", json={"workspace": "doc", "page": "accueil", "markdown": "x"}, headers=KEY).status_code == 404



def test_reading_a_crm_page_says_what_it_is(client, repo):
    from wiki.domain.model import Property

    repo.set_properties("doc", "accueil/architecture", (Property("type", "crm"),))

    assert call(client, "read_page", page="accueil/architecture")["structuredContent"]["crm"] == "crm"
    assert call(client, "read_page", page="accueil")["structuredContent"]["crm"] is None

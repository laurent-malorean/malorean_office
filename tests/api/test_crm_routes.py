"""CRM dans l'interface web : créer un CRM sous une page, y créer des personnes, ajouter, modifier et supprimer leurs
actions, enregistrer leurs notes."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

PERSON = "/api/workspaces/doc/crm-person/accueil/clients/jean-dupont"
ACTIONS = "/api/workspaces/doc/crm-actions/accueil/clients/jean-dupont"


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


def create_crm(client):
    version = client.get("/api/workspaces/doc/pages/accueil").json()["version"]
    return client.post("/api/workspaces/doc/crms/accueil", json={"title": "Clients", "position": 1, "version": version})


def create_jean(client, fields=None):
    create_crm(client)
    return client.post("/api/workspaces/doc/crm-people/accueil/clients", json={"title": "Jean Dupont", "fields": fields or {}})


def version(client):
    return client.get(PERSON).json()["version"]


def add(client, **fields):
    body = {"version": version(client), "direction": "OUT", "date": "2026-10-26", "title": "Appel pour une démo", **fields}
    return client.post(ACTIONS, json=body)


def test_create_a_crm_under_a_page(root, client):
    response = create_crm(client)

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/clients", "title": "Clients"}
    assert client.get("/api/workspaces/doc/pages/accueil/clients").json()["crm"] is True
    assert (root / "doc/wiki/accueil/clients.md").read_text(encoding="utf-8") == "---\ntitle: Clients\ntype: crm\n---\n"


def test_create_a_person_then_open_it(root, client):
    response = create_jean(client, {"fonction": "Acheteur", "email": "jean@globex.fr"})

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/clients/jean-dupont", "title": "Jean Dupont"}
    assert client.get("/api/workspaces/doc/pages/accueil/clients/jean-dupont").json()["crm_person"] is True
    person = client.get(PERSON).json()
    assert person["crm"] == {"id": "accueil/clients", "title": "Clients"}
    assert person["company"] == "NODATA"
    assert person["fields"] == {"fonction": "Acheteur", "email": "jean@globex.fr", "telephone": "", "linkedin": ""}
    assert person["actions"] == []
    assert (root / "doc/wiki/accueil/clients/jean-dupont.md").read_text(encoding="utf-8") == (
        "---\ntitle: Jean Dupont\ntype: crm-personne\nfonction: Acheteur\nemail: jean@globex.fr\n---\n## Actions\n"
    )


def test_the_same_name_twice_is_refused(client):
    create_jean(client)

    again = client.post("/api/workspaces/doc/crm-people/accueil/clients", json={"title": "Jean  Dupont", "fields": {}})

    assert again.status_code == 409


def test_add_an_action_signed_by_the_person_logged_in(root, client):
    create_jean(client)

    response = add(client, direction="IN", status="Done", channel="e-mail", description="Pour **3** postes.")

    assert response.status_code == 201
    action = client.get(PERSON).json()["actions"][0]
    assert {k: action[k] for k in ("direction", "status", "date", "title", "channel", "author", "company")} == {
        "direction": "IN", "status": "TODO", "date": "2026-10-26", "title": "Appel pour une démo",
        "channel": "e-mail", "author": "laurent", "company": "NODATA",
    }
    assert action["description_blocks"][0]["spans"][1] == {"text": "3", "marks": ["bold"]}
    assert "### 2026-10-26 · IN · TODO · Appel pour une démo\n<!-- canal: e-mail · auteur: laurent · entreprise: NODATA -->" in (
        root / "doc/wiki/accueil/clients/jean-dupont.md").read_text(encoding="utf-8")


def test_update_then_delete_an_action(client):
    create_jean(client)
    add(client)

    updated = client.put(f"{ACTIONS}?index=0", json={
        "version": version(client), "direction": "OUT", "status": "Cancel", "date": "2026-10-27", "title": "Démo annulée",
    })
    assert updated.status_code == 200
    assert [(a["status"], a["title"]) for a in client.get(PERSON).json()["actions"]] == [("Cancel", "Démo annulée")]

    deleted = client.delete(f"{ACTIONS}?index=0&version={version(client)}")
    assert deleted.status_code == 200
    assert client.get(PERSON).json()["actions"] == []


def test_an_invalid_action_or_a_stale_version_is_refused(client):
    create_jean(client)

    assert add(client, date="hier").status_code == 422
    stale = client.post(ACTIONS, json={"version": "perimee", "direction": "IN", "date": "2026-10-26", "title": "Devis"})
    assert stale.status_code == 409


def test_save_the_notes(client):
    create_jean(client)

    saved = client.put("/api/workspaces/doc/crm-notes/accueil/clients/jean-dupont",
                       json={"version": version(client), "notes": "Appeler le **matin**."})

    assert saved.status_code == 200
    person = client.get(PERSON).json()
    assert person["notes"] == "Appeler le **matin**."
    assert person["notes_blocks"][0]["spans"][1] == {"text": "matin", "marks": ["bold"]}


def test_the_crm_lists_its_people(client):
    create_jean(client, {"fonction": "Acheteur"})
    add(client, date="2026-10-20", title="Devis envoyé")

    crm = client.get("/api/workspaces/doc/crm/accueil/clients").json()

    assert crm["title"] == "Clients"
    assert crm["people"] == [{
        "id": "accueil/clients/jean-dupont", "title": "Jean Dupont", "company": "NODATA", "function": "Acheteur",
        "latest": {"date": "2026-10-20", "direction": "OUT", "status": "Done", "title": "Devis envoyé"},
    }]


def test_an_ordinary_page_is_neither_a_crm_nor_a_person(client):
    assert client.get("/api/workspaces/doc/crm/accueil").status_code == 422
    assert client.get("/api/workspaces/doc/crm-person/accueil").status_code == 422


def test_the_crm_gives_the_actions_of_its_people_for_its_board(client):
    create_jean(client)
    add(client, direction="IN", title="Demande de devis", channel="e-mail")

    crm = client.get("/api/workspaces/doc/crm/accueil/clients").json()

    assert crm["actions"] == [{
        "person": {"id": "accueil/clients/jean-dupont", "title": "Jean Dupont"}, "version": version(client), "index": 0,
        "direction": "IN", "status": "TODO", "date": "2026-10-26", "title": "Demande de devis", "channel": "e-mail",
        "description": "", "author": "laurent", "company": "NODATA",
    }]
    assert crm["statuses"] == ["TODO", "Progress", "WaitingFor", "Done", "Cancel"]
    assert "appel" in crm["channels"]

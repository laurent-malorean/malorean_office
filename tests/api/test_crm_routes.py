"""CRM dans l'interface web : créer un CRM sous une page, y créer des personnes, leur ajouter des actions (une page
chacune), les modifier et les envoyer à la corbeille, enregistrer les notes d'une personne."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

PERSON = "/api/workspaces/doc/crm-person/accueil/clients/personnes/jean-dupont"
ACTIONS = "/api/workspaces/doc/crm-actions/accueil/clients/personnes/jean-dupont"
DEVIS = "/api/workspaces/doc/crm-action/accueil/clients/actions/2026-10-26-demande-de-devis"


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


def action_version(client):
    return client.get("/api/workspaces/doc/pages/accueil/clients/actions/2026-10-26-demande-de-devis").json()["version"]


def add(client, **fields):
    return client.post(ACTIONS, json={"direction": "IN", "date": "2026-10-26", "title": "Demande de devis", **fields})


def test_create_a_crm_under_a_page(root, client):
    response = create_crm(client)

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/clients", "title": "Clients"}
    assert client.get("/api/workspaces/doc/pages/accueil/clients").json()["crm"] is True
    assert (root / "doc/wiki/accueil/clients.md").read_text(encoding="utf-8") == "---\ntitle: Clients\ntype: crm\n---\n"


def test_create_a_person_then_open_it(client):
    response = create_jean(client, {"fonction": "Acheteur", "email": "jean@globex.fr"})

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/clients/personnes/jean-dupont", "title": "Jean Dupont"}
    assert client.get("/api/workspaces/doc/pages/accueil/clients/personnes/jean-dupont").json()["crm_person"] is True
    person = client.get(PERSON).json()
    assert person["crm"] == {"id": "accueil/clients", "title": "Clients"}
    assert person["company"] == "NODATA"
    assert person["fields"] == {"fonction": "Acheteur", "email": "jean@globex.fr", "telephone": "", "linkedin": ""}
    assert person["actions"] == []


def test_the_same_name_twice_is_refused(client):
    create_jean(client)

    again = client.post("/api/workspaces/doc/crm-people/accueil/clients", json={"title": "Jean  Dupont", "fields": {}})

    assert again.status_code == 409


def test_add_an_action_signed_by_the_person_logged_in(client):
    create_jean(client)

    response = add(client, status="Done", channel="e-mail", description="Pour **3** postes.")

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/clients/actions/2026-10-26-demande-de-devis", "title": "Demande de devis"}
    action = client.get(PERSON).json()["actions"][0]
    assert {k: action[k] for k in ("id", "direction", "status", "date", "title", "channel", "author", "company")} == {
        "id": "accueil/clients/actions/2026-10-26-demande-de-devis", "direction": "IN", "status": "TODO",
        "date": "2026-10-26", "title": "Demande de devis", "channel": "e-mail", "author": "laurent", "company": "NODATA",
    }
    assert action["version"] == action_version(client)
    assert client.get("/api/workspaces/doc/pages/accueil/clients/actions/2026-10-26-demande-de-devis").json()["crm_action"] is True


def test_update_then_delete_an_action(client):
    create_jean(client)
    add(client)

    updated = client.put(DEVIS, json={
        "version": action_version(client), "direction": "OUT", "status": "Cancel", "date": "2026-10-27", "title": "Démo annulée",
    })
    assert updated.status_code == 200
    assert [(a["status"], a["title"]) for a in client.get(PERSON).json()["actions"]] == [("Cancel", "Démo annulée")]

    deleted = client.delete(DEVIS)
    assert deleted.status_code == 204
    assert client.get(PERSON).json()["actions"] == []
    assert [e["title"] for e in client.get("/api/workspaces/doc/trash").json()] == ["Démo annulée"]


def test_an_invalid_action_or_a_stale_version_is_refused(client):
    create_jean(client)

    assert add(client, date="hier").status_code == 422
    add(client)
    stale = client.put(DEVIS, json={"version": "perimee", "direction": "IN", "status": "TODO", "date": "2026-10-26", "title": "Devis"})
    assert stale.status_code == 409


def test_save_the_notes(client):
    create_jean(client)

    saved = client.put("/api/workspaces/doc/crm-notes/accueil/clients/personnes/jean-dupont",
                       json={"version": client.get(PERSON).json()["version"], "notes": "Appeler le **matin**."})

    assert saved.status_code == 200
    person = client.get(PERSON).json()
    assert person["notes"] == "Appeler le **matin**."
    assert person["notes_blocks"][0]["spans"][1] == {"text": "matin", "marks": ["bold"]}


def test_the_crm_lists_its_people_and_the_actions_for_its_board(client):
    create_jean(client, {"fonction": "Acheteur"})
    add(client, channel="e-mail")

    crm = client.get("/api/workspaces/doc/crm/accueil/clients").json()

    assert crm["title"] == "Clients"
    assert crm["people"] == [{
        "id": "accueil/clients/personnes/jean-dupont", "title": "Jean Dupont", "company": "NODATA", "company_id": None,
        "function": "Acheteur",
    }]
    assert crm["actions"] == [{
        "id": "accueil/clients/actions/2026-10-26-demande-de-devis", "version": action_version(client),
        "person": {"id": "accueil/clients/personnes/jean-dupont", "title": "Jean Dupont"},
        "direction": "IN", "status": "TODO", "date": "2026-10-26", "title": "Demande de devis", "channel": "e-mail",
        "description": "", "author": "laurent", "company": "NODATA",
    }]
    assert crm["statuses"] == ["TODO", "Progress", "WaitingFor", "Done", "Cancel"]
    assert "appel" in crm["channels"]


def test_an_ordinary_page_is_neither_a_crm_nor_a_person(client):
    assert client.get("/api/workspaces/doc/crm/accueil").status_code == 422
    assert client.get("/api/workspaces/doc/crm-person/accueil").status_code == 422


# --- Entreprises (livrable 48) ---

COMPANY = "/api/workspaces/doc/crm-company/accueil/clients/entreprises/acme"


def create_acme(client):
    return client.post("/api/workspaces/doc/crm-companies/accueil/clients", json={"title": "Acme", "fields": {"secteur": "Industrie"}})


def test_create_a_company_then_open_it(client):
    create_crm(client)

    response = create_acme(client)

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/clients/entreprises/acme", "title": "Acme"}
    assert client.get("/api/workspaces/doc/pages/accueil/clients/entreprises/acme").json()["crm_company"] is True
    company = client.get(COMPANY).json()
    assert (company["title"], company["crm"]["id"], company["fields"]["secteur"]) == ("Acme", "accueil/clients", "Industrie")
    assert company["people"] == [] and company["former"] == []


def test_a_person_created_in_a_company_then_changing_company(client):
    create_crm(client)
    create_acme(client)
    client.post("/api/workspaces/doc/crm-people/accueil/clients",
                json={"title": "Jean Dupont", "fields": {}, "company": "accueil/clients/entreprises/acme"})
    add(client, title="Devis chez Acme")

    company = client.get(COMPANY).json()
    assert [p["title"] for p in company["people"]] == ["Jean Dupont"]
    assert [a["title"] for a in company["people"][0]["actions"]] == ["Devis chez Acme"]

    changed = client.put("/api/workspaces/doc/crm-career/accueil/clients/personnes/jean-dupont",
                         json={"version": client.get(PERSON).json()["version"], "company": None, "date": "2099-01-01"})

    assert changed.status_code == 200
    person = client.get(PERSON).json()
    assert (person["company"], person.get("company_id")) == ("NODATA", None)  # sans entreprise : pas de page
    assert [(s["company"], s["end"]) for s in person["career"]] == [("Acme", "2099-01-01")]
    assert person["actions"][0]["company"] == "Acme"  # l'entreprise du moment, par son titre
    assert person["companies"] == [{"id": "accueil/clients/entreprises/acme", "title": "Acme"}]
    assert [p["title"] for p in client.get(COMPANY).json()["former"]] == ["Jean Dupont"]


def test_the_crm_lists_its_companies(client):
    create_crm(client)
    create_acme(client)

    crm = client.get("/api/workspaces/doc/crm/accueil/clients").json()

    assert crm["companies"] == [{"id": "accueil/clients/entreprises/acme", "title": "Acme"}]


def test_a_known_email_is_reported(client):
    create_jean(client, {"email": "jean@acme.fr"})
    client.post("/api/workspaces/doc/crm-people/accueil/clients", json={"title": "Jean Doublon", "fields": {"email": "jean@acme.fr"}})

    assert client.get(PERSON).json()["same_email"] == [{"id": "accueil/clients/personnes/jean-doublon", "title": "Jean Doublon"}]


def test_a_bad_company_change_is_refused(client):
    create_jean(client)

    unknown = client.put("/api/workspaces/doc/crm-career/accueil/clients/personnes/jean-dupont",
                         json={"version": client.get(PERSON).json()["version"], "company": "accueil/clients/entreprises/x", "date": "2026-01-01"})

    assert unknown.status_code == 422

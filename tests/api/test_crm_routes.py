"""CRM dans l'interface web : créer un CRM sous une page, y créer des personnes, leur ajouter des actions (une page
chacune), les modifier et les envoyer à la corbeille, enregistrer les notes d'une personne."""

from pathlib import Path


import pytest
from fastapi.testclient import TestClient

from tests.fakes import InMemoryAccounts
from wiki.api.app import create_app
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

PERSON = "/api/workspaces/doc/crm-person/accueil/clients/personnes/jean-dupont"
ACTIONS = "/api/workspaces/doc/crm-actions/accueil/clients"
JEAN = "accueil/clients/personnes/jean-dupont"
DEVIS = "/api/workspaces/doc/crm-action/accueil/clients/actions/2026-10-26-demande-de-devis"
PROJECTS = "/api/workspaces/doc/crm-projects/accueil/clients"
SITE = "/api/workspaces/doc/crm-project/accueil/clients/projets/refonte-du-site"
MOBILE = "/api/workspaces/doc/crm-project/accueil/clients/projets/site-mobile"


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
    return client.post(ACTIONS, json={"date": "2026-10-26", "title": "Demande de devis", "persons": [JEAN], **fields})


def test_create_a_crm_under_a_page(root, client):
    response = create_crm(client)

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/clients", "title": "Clients"}
    assert client.get("/api/workspaces/doc/pages/accueil/clients").json()["crm"] is True
    assert (root / "doc/wiki/accueil/clients.md").read_text(encoding="utf-8") == "---\ntype: crm\n---\n# Clients\n"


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


def test_add_an_action_to_the_crm(client):
    create_jean(client)

    response = add(client, status="Done", channel="e-mail", description="Pour **3** postes.")

    assert response.status_code == 201
    assert response.json() == {"id": "accueil/clients/actions/2026-10-26-demande-de-devis", "title": "Demande de devis"}
    action = client.get(PERSON).json()["actions"][0]
    assert {k: action[k] for k in ("id", "status", "date", "title", "channel")} == {
        "id": "accueil/clients/actions/2026-10-26-demande-de-devis", "status": "Done",
        "date": "2026-10-26", "title": "Demande de devis", "channel": "e-mail",
    }
    assert action["version"] == action_version(client)
    assert client.get("/api/workspaces/doc/pages/accueil/clients/actions/2026-10-26-demande-de-devis").json()["crm_action"] is True


def test_update_then_delete_an_action(client):
    create_jean(client)
    add(client)

    updated = client.put(DEVIS, json={
        "version": action_version(client), "status": "Cancel", "date": "2026-10-27", "title": "Démo annulée",
    })
    assert updated.status_code == 200
    assert [(a["status"], a["title"]) for a in client.get(PERSON).json()["actions"]] == [("Cancel", "Démo annulée")]

    deleted = client.delete(DEVIS)
    assert deleted.status_code == 204
    assert client.get(PERSON).json()["actions"] == []
    assert [e["title"] for e in client.get("/api/workspaces/doc/trash").json()] == ["Démo annulée"]


PREPARATION = [{"name": "Préparation", "items": [{"text": "Chiffrer", "done": True}, {"text": "Relire", "done": False}]}]


def test_an_action_is_created_and_read_with_its_checklists(client):
    create_jean(client)
    add(client, description="Texte.", checklists=PREPARATION)

    action = client.get(PERSON).json()["actions"][0]
    assert (action["description"], action["checklists"]) == ("Texte.", PREPARATION)


def test_saving_an_action_replaces_its_checklists_and_omitting_them_keeps_them(client):
    create_jean(client)
    add(client, checklists=PREPARATION)
    body = {"status": "TODO", "date": "2026-10-26", "title": "Demande de devis"}

    assert client.put(DEVIS, json={**body, "version": action_version(client)}).status_code == 200
    assert client.get(PERSON).json()["actions"][0]["checklists"] == PREPARATION

    done = [{"name": "Préparation", "items": [{"text": "Chiffrer", "done": True}]}]
    assert client.put(DEVIS, json={**body, "version": action_version(client), "checklists": done}).status_code == 200
    assert client.get(PERSON).json()["actions"][0]["checklists"] == done


def test_an_invalid_action_or_a_stale_version_is_refused(client):
    create_jean(client)

    assert add(client, date="hier").status_code == 422
    add(client)
    stale = client.put(DEVIS, json={"version": "perimee", "status": "TODO", "date": "2026-10-26", "title": "Devis"})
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
        "function": "Acheteur", "tags": [],
    }]
    assert crm["actions"] == [{
        "id": "accueil/clients/actions/2026-10-26-demande-de-devis", "version": action_version(client),
        "persons": [{"id": "accueil/clients/personnes/jean-dupont", "title": "Jean Dupont", "company": "NODATA", "company_id": None}],
        "notes": [], "status": "TODO", "date": "2026-10-26", "title": "Demande de devis", "channel": "e-mail",
        "description": "", "project_id": None, "checklists": [], "comments": [], "rank": None, "color": "", "tags": [],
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
    assert person["actions"][0]["persons"][0]["company"] == "Acme"  # l'entreprise du moment, par son titre
    assert person["companies"] == [{"id": "accueil/clients/entreprises/acme", "title": "Acme"}]
    assert [p["title"] for p in client.get(COMPANY).json()["former"]] == ["Jean Dupont"]


def test_the_crm_lists_its_companies(client):
    create_crm(client)
    create_acme(client)

    crm = client.get("/api/workspaces/doc/crm/accueil/clients").json()

    assert crm["companies"] == [{"id": "accueil/clients/entreprises/acme", "title": "Acme", "tags": []}]


def test_a_known_email_is_reported(client):
    create_jean(client, {"email": "jean@acme.fr"})
    client.post("/api/workspaces/doc/crm-people/accueil/clients", json={"title": "Jean Doublon", "fields": {"email": "jean@acme.fr"}})

    assert client.get(PERSON).json()["same_email"] == [{"id": "accueil/clients/personnes/jean-doublon", "title": "Jean Doublon"}]


def test_a_bad_company_change_is_refused(client):
    create_jean(client)

    unknown = client.put("/api/workspaces/doc/crm-career/accueil/clients/personnes/jean-dupont",
                         json={"version": client.get(PERSON).json()["version"], "company": "accueil/clients/entreprises/x", "date": "2026-01-01"})

    assert unknown.status_code == 422


# --- Les projets du CRM ---


def projects_of(client):
    return client.get("/api/workspaces/doc/crm/accueil/clients").json()["projects"]


def create_two_projects(client):
    create_crm(client)
    client.post(PROJECTS, json={"title": "Refonte du site"})
    client.post(PROJECTS, json={"title": "Site mobile"})


def test_create_a_project_with_the_least_used_color_then_list_it_with_the_palette(client):
    create_crm(client)

    created = client.post(PROJECTS, json={"title": "Refonte du site"})

    assert created.status_code == 201
    assert created.json()["id"] == "accueil/clients/projets/refonte-du-site"
    crm = client.get("/api/workspaces/doc/crm/accueil/clients").json()
    assert [(p["id"], p["title"], p["color"]) for p in crm["projects"]] == [
        ("accueil/clients/projets/refonte-du-site", "Refonte du site", "rouge")
    ]
    assert crm["projects"][0]["version"]
    assert len(crm["colors"]) == 10 and crm["colors"][:2] == ["rouge", "orange"]


def test_a_project_is_renamed_and_recolored_in_one_request(client):
    create_two_projects(client)
    version = projects_of(client)[0]["version"]

    saved = client.put(SITE, json={"version": version, "title": "Refonte 2027", "color": "bleu"})

    assert saved.status_code == 200 and saved.json()["version"] != version
    assert [(p["title"], p["color"]) for p in projects_of(client)] == [("Refonte 2027", "bleu"), ("Site mobile", "orange")]


def test_two_projects_can_share_a_color_and_an_unknown_color_is_refused(client):
    create_two_projects(client)
    mobile_version = projects_of(client)[1]["version"]

    assert client.post(PROJECTS, json={"title": "Salon", "color": "rouge"}).status_code == 201
    assert client.put(MOBILE, json={"version": mobile_version, "color": "rouge"}).status_code == 200
    unknown = client.post(PROJECTS, json={"title": "Autre", "color": "fuchsiaa"})
    assert unknown.status_code == 422 and "couleur" in unknown.json()["detail"]


def test_a_project_changed_meanwhile_is_not_overwritten_and_a_person_is_not_a_project(client):
    create_two_projects(client)
    create_jean(client)

    assert client.put(SITE, json={"version": "périmée", "title": "X"}).status_code == 409
    person_version = client.get(PERSON).json()["version"]
    refused = client.put("/api/workspaces/doc/crm-project/accueil/clients/personnes/jean-dupont", json={"version": person_version, "title": "X"})
    assert refused.status_code == 422


def test_delete_a_project_sends_it_to_the_trash(client):
    create_two_projects(client)

    assert client.delete(SITE).status_code == 204

    assert [p["title"] for p in projects_of(client)] == ["Site mobile"]
    assert [e["title"] for e in client.get("/api/workspaces/doc/trash").json()] == ["Refonte du site"]


# --- Le projet d'une action ---

SITE_ID = "accueil/clients/projets/refonte-du-site"
MOBILE_ID = "accueil/clients/projets/site-mobile"


def project_ids(client):
    return [a["project_id"] for a in client.get("/api/workspaces/doc/crm/accueil/clients").json()["actions"]]


def put_action(client, **fields):
    body = {"version": action_version(client), "status": "TODO", "date": "2026-10-26", "title": "Demande de devis", **fields}
    return client.put(DEVIS, json=body)


def test_an_action_is_added_in_a_project_then_moved_to_another_or_freed(client):
    create_jean(client)
    client.post(PROJECTS, json={"title": "Refonte du site"})
    client.post(PROJECTS, json={"title": "Site mobile"})

    assert add(client, project=SITE_ID).status_code == 201
    assert project_ids(client) == [SITE_ID]
    assert put_action(client, project=MOBILE_ID).status_code == 200
    assert project_ids(client) == [MOBILE_ID]
    assert put_action(client).status_code == 200  # sans projet : l'action est libérée
    assert project_ids(client) == [None]


def test_a_project_that_is_not_a_project_of_the_crm_is_refused_for_an_action(client):
    create_jean(client)

    refused = add(client, project="accueil/clients/personnes/jean-dupont")

    assert refused.status_code == 422 and "n'est pas un projet de ce CRM" in refused.json()["detail"]
    assert add(client).status_code == 201
    assert put_action(client, project="accueil/clients/projets/inconnu").status_code == 422


def test_a_person_sheet_and_a_company_sheet_list_the_projects_for_the_dropdown(client):
    create_jean(client)
    client.post(PROJECTS, json={"title": "Refonte du site"})
    client.post("/api/workspaces/doc/crm-companies/accueil/clients", json={"title": "Acme"})

    person = client.get(PERSON).json()
    company = client.get("/api/workspaces/doc/crm-company/accueil/clients/entreprises/acme").json()

    for sheet in (person, company):
        assert [(p["id"], p["title"], p["color"]) for p in sheet["projects"]] == [(SITE_ID, "Refonte du site", "rouge")]


def test_my_day_lists_the_late_and_due_today_actions_of_the_workspace_crms(root):
    from tests.fakes import FixedClock
    app = create_app(FileSystemWorkspaceRepository(root), accounts=InMemoryAccounts({"laurent": "x"}), secret_key="k",
                     day_clock=FixedClock("2026-10-27"))
    with TestClient(app) as client:
        client.post("/api/connexion", json={"login": "laurent", "password": "x"})
        create_jean(client)
        add(client, title="Vieille", date="2026-10-23")
        add(client, title="Du jour", date="2026-10-27")
        add(client, title="Demain", date="2026-10-28")

        day = client.get("/api/workspaces/doc/my-day").json()

        assert day["today"] == "2026-10-27"
        assert [(c["id"], c["title"]) for c in day["crms"]] == [("accueil/clients", "Clients")]
        assert [(a["title"], a["late_days"], a["due_today"], a["persons"][0]["title"]) for a in day["crms"][0]["actions"]] == [
            ("Vieille", 4, False, "Jean Dupont"), ("Du jour", 0, True, "Jean Dupont")]



def test_a_comment_added_to_an_action_keeps_its_date_and_has_no_author(client):
    create_jean(client)
    add(client)
    body = {"status": "TODO", "date": "2026-10-26", "title": "Demande de devis"}

    comment = {"date": "2026-11-02 10:12", "text": "Relancé par téléphone"}
    assert client.put(DEVIS, json={**body, "version": action_version(client), "comments": [comment]}).status_code == 200
    saved = client.get(PERSON).json()["actions"][0]["comments"]
    assert saved == [comment]

    assert client.put(DEVIS, json={**body, "version": action_version(client)}).status_code == 200
    assert client.get(PERSON).json()["actions"][0]["comments"] == saved  # omis : gardés


def test_a_comment_with_a_wrong_date_is_refused(client):
    create_jean(client)
    add(client)
    body = {"status": "TODO", "date": "2026-10-26", "title": "Demande de devis"}

    refused = client.put(DEVIS, json={**body, "version": action_version(client), "comments": [{"date": "hier", "text": "Relancé"}]})

    assert refused.status_code == 422


def test_the_actions_of_a_column_are_ordered_by_hand_and_the_rank_is_read_back(client):
    create_jean(client)
    ids = [add(client, title=title, status="TODO").json()["id"] for title in ("Premier", "Deuxième")]

    ordered = client.put("/api/workspaces/doc/crm-order/accueil/clients", json={"ids": [ids[1], ids[0]]})

    assert ordered.status_code == 204
    ranks = {a["title"]: a["rank"] for a in client.get(PERSON).json()["actions"]}
    assert ranks == {"Deuxième": 1, "Premier": 2}


def test_ordering_something_that_is_not_an_action_of_the_crm_is_refused(client):
    create_jean(client)

    wrong = client.put("/api/workspaces/doc/crm-order/accueil/clients", json={"ids": ["accueil/clients/personnes/jean-dupont"]})

    assert wrong.status_code == 422


def test_an_action_is_created_for_the_crm_without_a_person_then_gets_one_or_loses_it(client):
    create_jean(client)
    created = client.post("/api/workspaces/doc/crm-actions/accueil/clients", json={"date": "2026-10-26", "title": "Préparer la démo"})
    assert created.status_code == 201
    action = created.json()["id"]
    body = {"status": "Done", "date": "2026-10-26", "title": "Préparer la démo"}
    url = f"/api/workspaces/doc/crm-action/{action}"

    crm = client.get("/api/workspaces/doc/crm/accueil/clients").json()
    assert [(a["title"], a["persons"]) for a in crm["actions"]] == [("Préparer la démo", [])]
    assert client.get(PERSON).json()["actions"] == []

    version = client.get("/api/workspaces/doc/crm/accueil/clients").json()["actions"][0]["version"]
    assert client.put(url, json={**body, "version": version, "persons": [JEAN]}).status_code == 200
    assert [a["title"] for a in client.get(PERSON).json()["actions"]] == ["Préparer la démo"]

    version = client.get(PERSON).json()["actions"][0]["version"]
    assert client.put(url, json={**body, "version": version}).status_code == 200  # sans « persons » : inchangées
    assert len(client.get(PERSON).json()["actions"]) == 1

    version = client.get(PERSON).json()["actions"][0]["version"]
    assert client.put(url, json={**body, "version": version, "persons": []}).status_code == 200  # [] : plus de personne
    assert client.get(PERSON).json()["actions"] == []


STEPS = "/api/workspaces/doc/crm-steps/accueil/clients"
CRM_URL = "/api/workspaces/doc/crm/accueil/clients"


def test_the_crm_lists_its_statuses_and_its_steps_are_changed_from_the_screen(client):
    create_jean(client)
    add(client, status="Progress")
    assert client.get(CRM_URL).json()["statuses"] == ["TODO", "Progress", "WaitingFor", "Done", "Cancel"]

    changed = client.put(STEPS, json={"steps": [{"name": "À chiffrer"}, {"name": "En cours", "was": "Progress"}]})

    assert changed.status_code == 204
    crm = client.get(CRM_URL).json()
    assert crm["statuses"] == ["TODO", "À chiffrer", "En cours", "Done", "Cancel"]
    assert [a["status"] for a in crm["actions"]] == ["En cours"]  # l'action a suivi son étape renommée
    assert client.get(PERSON).json()["statuses"] == crm["statuses"]


def test_bad_steps_and_unknown_statuses_are_refused(client):
    create_jean(client)
    add(client)

    wrong = client.put(STEPS, json={"steps": [{"name": "Done"}]})
    assert wrong.status_code == 422
    assert "étapes refusées" in wrong.json()["detail"]

    body = {"status": "Inventé", "date": "2026-10-26", "title": "Demande de devis"}
    refused = client.put(DEVIS, json={**body, "version": action_version(client)})
    assert refused.status_code == 422
    assert "statut inconnu" in refused.json()["detail"]


def test_an_action_is_created_in_the_status_of_its_column(client):
    create_jean(client)

    response = client.post(ACTIONS, json={"status": "WaitingFor", "date": "2026-10-26", "title": "Demande de devis", "persons": [JEAN]})

    assert response.status_code == 201
    action = client.get(PERSON).json()["actions"][0]
    assert action["status"] == "WaitingFor"


def test_an_action_has_a_color_given_at_creation_and_changed_by_put(client):
    create_jean(client)
    add(client, color="vert")
    assert client.get(PERSON).json()["actions"][0]["color"] == "vert"

    body = {"version": action_version(client), "status": "TODO", "date": "2026-10-26", "title": "Demande de devis", "color": "rouge"}
    assert client.put(DEVIS, json=body).status_code == 200
    assert client.get(PERSON).json()["actions"][0]["color"] == "rouge"


def test_an_action_has_tags_given_at_creation_and_changed_by_put(client):
    create_jean(client)
    add(client, tags=["Urgent"])
    assert client.get(PERSON).json()["actions"][0]["tags"] == ["Urgent"]

    body = {"version": action_version(client), "status": "TODO", "date": "2026-10-26", "title": "Demande de devis", "tags": ["Urgent", "Démo"]}
    assert client.put(DEVIS, json=body).status_code == 200
    assert client.get(PERSON).json()["actions"][0]["tags"] == ["Urgent", "Démo"]


def test_an_action_has_linked_notes_given_at_creation_and_changed_by_put(client):
    create_jean(client)
    created = client.post("/api/workspaces/doc/children/accueil", json={"title": "Cahier des charges", "position": 0, "version": client.get("/api/workspaces/doc/pages/accueil").json()["version"]})
    assert created.status_code == 201, created.text
    assert add(client, notes=["Cahier des charges", "Note absente"]).status_code == 201

    notes = client.get(PERSON).json()["actions"][0]["notes"]
    assert [(n["title"], n.get("page")) for n in notes] == [("Cahier des charges", "accueil/cahier-des-charges"), ("Note absente", None)]

    body = {"status": "TODO", "date": "2026-10-26", "title": "Demande de devis", "version": action_version(client)}
    assert client.put(DEVIS, json={**body, "notes": ["Plan"]}).status_code == 200
    assert [n["title"] for n in client.get(PERSON).json()["actions"][0]["notes"]] == ["Plan"]


def test_the_tags_of_a_company_a_person_a_project_and_the_crm_are_changed_and_read(client):
    create_jean(client)
    client.post("/api/workspaces/doc/crm-companies/accueil/clients", json={"title": "Acme"})
    client.post(PROJECTS, json={"title": "Refonte du site"})

    for page in ("accueil/clients", "accueil/clients/entreprises/acme", "accueil/clients/personnes/jean-dupont", "accueil/clients/projets/refonte-du-site"):
        version = client.get(f"/api/workspaces/doc/pages/{page}").json()["version"]
        assert client.put(f"/api/workspaces/doc/crm-tags/{page}", json={"version": version, "tags": ["Client", "client", "Salon"]}).status_code == 200

    crm = client.get("/api/workspaces/doc/crm/accueil/clients").json()
    assert crm["tags"] == ["Client", "Salon"]
    assert crm["companies"][0]["tags"] == ["Client", "Salon"] and crm["people"][0]["tags"] == ["Client", "Salon"] and crm["projects"][0]["tags"] == ["Client", "Salon"]
    assert client.get(PERSON).json()["tags"] == ["Client", "Salon"]
    assert client.get("/api/workspaces/doc/crm-company/accueil/clients/entreprises/acme").json()["tags"] == ["Client", "Salon"]


def test_tags_changed_on_a_stale_version_or_on_another_page_are_refused(client):
    create_jean(client)

    stale = client.put("/api/workspaces/doc/crm-tags/accueil/clients/personnes/jean-dupont", json={"version": "périmée", "tags": ["x"]})
    other = client.put("/api/workspaces/doc/crm-tags/accueil", json={"version": client.get("/api/workspaces/doc/pages/accueil").json()["version"], "tags": ["x"]})

    assert (stale.status_code, other.status_code) == (409, 422)

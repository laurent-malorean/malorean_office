"""CRM pour une IA (serveur MCP) : créer un CRM, ses entreprises, ses personnes ; ajouter des actions (signées par la
clé d'API), changer leur statut ; lire le CRM, une personne, une entreprise ; changer une personne d'entreprise."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import FixedClock, InMemoryAccounts
from wiki.api.app import create_app
from wiki.application.ports import ApiKey
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

KEY = {"Authorization": "Bearer wiki_cle"}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json", **KEY}


class Keys:
    def identify(self, key):
        return ApiKey("chatgpt", "doc") if key == "wiki_cle" else None


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nIntro.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root):
    app = create_app(FileSystemWorkspaceRepository(root), accounts=InMemoryAccounts({}), api_keys=Keys(), secret_key="k")
    with TestClient(app) as client:
        yield client


def call(client, tool, **arguments):
    arguments.setdefault("workspace", "doc")
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    return client.post("/api/mcp", json=body, headers=MCP_HEADERS).json()["result"]


def content(client, tool, **arguments):
    result = call(client, tool, **arguments)
    assert not result.get("isError"), result
    return result["structuredContent"]


def build(client):
    content(client, "create_crm", parent="accueil", title="Clients")
    content(client, "create_crm_company", crm="accueil/clients", title="Acme", fields={"secteur": "Industrie"})
    return content(client, "create_crm_person", crm="accueil/clients", title="Jean Dupont",
                   fields={"fonction": "Acheteur"}, company="accueil/clients/entreprises/acme")


def test_an_ai_builds_a_crm_and_reads_it(client):
    person = build(client)
    assert person["page"] == "accueil/clients/personnes/jean-dupont"

    action = content(client, "add_crm_action", crm="accueil/clients", persons=[person["page"]], direction="IN", title="Demande de devis",
                     channel="e-mail", description="Pour 3 postes.", date="2026-10-26")
    assert action["page"] == "accueil/clients/actions/2026-10-26-demande-de-devis"

    crm = content(client, "read_crm", crm="accueil/clients")
    assert crm["companies"] == [{"page": "accueil/clients/entreprises/acme", "title": "Acme"}]
    assert crm["people"] == [{"page": "accueil/clients/personnes/jean-dupont", "title": "Jean Dupont", "company": "Acme",
                              "function": "Acheteur", "open_actions": 1}]
    assert [(a["title"], a["status"], a["direction"], a["author"], [(p["title"], p["company"]) for p in a["persons"]]) for a in crm["actions"]] == [
        ("Demande de devis", "TODO", "IN", "clé chatgpt", [("Jean Dupont", "Acme")]),
    ]
    assert crm["open_actions"] == 1


def test_an_ai_changes_the_status_of_an_action_only_what_it_gives(client):
    person = build(client)
    action = content(client, "add_crm_action", crm="accueil/clients", persons=[person["page"]], direction="OUT", title="Appel", date="2026-10-20",
                     status="WaitingFor", description="Rappeler.")

    content(client, "update_crm_action", action=action["page"], status="Done")

    read = content(client, "read_crm_person", person=person["page"])
    assert [(a["title"], a["status"], a["date"], a["description"]) for a in read["actions"]] == [
        ("Appel", "Done", "2026-10-20", "Rappeler."),
    ]
    assert (read["company"], read["fields"]["fonction"]) == ("Acme", "Acheteur")


def test_an_ai_moves_a_person_to_another_company_and_reads_the_companies(client):
    person = build(client)
    content(client, "create_crm_company", crm="accueil/clients", title="Globex")

    content(client, "change_crm_company", person=person["page"], company="accueil/clients/entreprises/globex", date="2099-01-01")

    read = content(client, "read_crm_person", person=person["page"])
    assert read["company"] == "Globex"
    assert [(s["company"], s["end"]) for s in read["career"]] == [("Acme", "2099-01-01"), ("Globex", "")]
    acme = content(client, "read_crm_company", company="accueil/clients/entreprises/acme")
    assert acme["people"] == [] and [p["title"] for p in acme["former"]] == ["Jean Dupont"]
    assert acme["fields"]["secteur"] == "Industrie"


def test_a_refused_change_comes_back_as_a_readable_message(client):
    person = build(client)

    result = call(client, "add_crm_action", crm="accueil/clients", persons=[person["page"]], direction="SIDE", title="X")

    assert result["isError"] is True
    assert "sens inconnu" in result["content"][0]["text"]


def test_an_ai_reads_which_actions_are_late_or_due_today(root):
    app = create_app(FileSystemWorkspaceRepository(root), accounts=InMemoryAccounts({}), api_keys=Keys(), secret_key="k",
                     day_clock=FixedClock("2026-10-27"))
    with TestClient(app) as client:
        person = build(client)
        for title, status, day in (("Vieille", "TODO", "2026-10-24"), ("Du jour", "Progress", "2026-10-27"),
                                   ("Demain", "TODO", "2026-10-28"), ("Finie", "Done", "2026-10-18")):
            content(client, "add_crm_action", crm="accueil/clients", persons=[person["page"]], direction="OUT", title=title, status=status, date=day)

        crm = content(client, "read_crm", crm="accueil/clients")
        assert {a["title"]: (a["late_days"], a["due_today"]) for a in crm["actions"]} == {
            "Vieille": (3, False), "Du jour": (0, True), "Demain": (0, False), "Finie": (0, False)}
        assert (crm["late_actions"], crm["due_today_actions"], crm["today"]) == (1, 1, "2026-10-27")

        read = content(client, "read_crm_person", person=person["page"])
        assert {a["title"]: a["late_days"] for a in read["actions"]}["Vieille"] == 3


def test_an_ai_adds_an_action_without_a_person_by_giving_the_crm_page(client):
    build(client)

    action = content(client, "add_crm_action", crm="accueil/clients", direction="OUT", title="Préparer la démo", date="2026-10-26")

    assert action["page"] == "accueil/clients/actions/2026-10-26-preparer-la-demo"
    crm = content(client, "read_crm", crm="accueil/clients")
    assert [(a["title"], a["persons"]) for a in crm["actions"]] == [("Préparer la démo", [])]


def test_an_ai_reads_the_statuses_of_the_crm(client):
    build(client)

    crm = content(client, "read_crm", crm="accueil/clients")

    assert crm["statuses"] == ["TODO", "Progress", "WaitingFor", "Done", "Cancel"]


def test_an_ai_adds_an_action_without_direction_and_gives_it_one_later(client):
    person = build(client)

    action = content(client, "add_crm_action", crm="accueil/clients", persons=[person["page"]], title="Point d'étape", date="2026-10-26")
    assert [(a["direction"], a["status"]) for a in content(client, "read_crm", crm="accueil/clients")["actions"]] == [("", "TODO")]

    content(client, "update_crm_action", action=action["page"], direction="OUT")
    assert [a["direction"] for a in content(client, "read_crm", crm="accueil/clients")["actions"]] == ["OUT"]


def test_an_ai_gives_an_action_a_color_and_reads_it(client):
    person = build(client)

    action = content(client, "add_crm_action", crm="accueil/clients", persons=[person["page"]], title="Démo", date="2026-10-26", color="violet")
    assert [a["color"] for a in content(client, "read_crm", crm="accueil/clients")["actions"]] == ["violet"]

    content(client, "update_crm_action", action=action["page"], color="")
    assert [a["color"] for a in content(client, "read_crm", crm="accueil/clients")["actions"]] == [""]


def test_an_ai_gives_an_action_tags_and_reads_them(client):
    person = build(client)

    action = content(client, "add_crm_action", crm="accueil/clients", persons=[person["page"]], title="Démo", date="2026-10-26", tags=["Salon"])
    assert [a["tags"] for a in content(client, "read_crm", crm="accueil/clients")["actions"]] == [["Salon"]]

    content(client, "update_crm_action", action=action["page"], tags=[])
    assert [a["tags"] for a in content(client, "read_crm", crm="accueil/clients")["actions"]] == [[]]


def test_an_ai_gives_an_action_several_persons_then_changes_them(client):
    person = build(client)
    marie = content(client, "create_crm_person", crm="accueil/clients", title="Marie Durand")
    action = content(client, "add_crm_action", crm="accueil/clients", persons=[person["page"], marie["page"]], title="Réunion", date="2026-10-26")

    def persons():
        return [(p["title"], p["company"]) for p in content(client, "read_crm", crm="accueil/clients")["actions"][0]["persons"]]

    assert persons() == [("Jean Dupont", "Acme"), ("Marie Durand", "NODATA")]

    content(client, "update_crm_action", action=action["page"], persons=[marie["page"]])
    assert persons() == [("Marie Durand", "NODATA")]

    content(client, "update_crm_action", action=action["page"], title="Réunion de lancement")  # sans « persons » : inchangées
    assert persons() == [("Marie Durand", "NODATA")]

"""CRM : créer un CRM sous une page, y créer des personnes, leur ajouter des actions (IN, OUT) avec un statut, les
modifier et les supprimer ; chaque geste n'écrit que le fichier de la personne."""

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.crm import (
    AddAction,
    CreateCrm,
    CreatePerson,
    DeleteAction,
    OpenCrm,
    OpenPerson,
    SaveNotes,
    UpdateAction,
)
from wiki.application.ports import AlreadyExists, VersionConflict
from wiki.application.reading import OpenPage
from wiki.application.writing import CreateChildPage
from wiki.domain.crm import Action, InvalidAction, NotACrm, NotAPerson
from wiki.domain.model import PageHasNoSubPages, PageId, Property

ACCUEIL = PageId.parse("accueil")
CRM = PageId.parse("accueil/clients")
JEAN = PageId.parse("accueil/clients/jean-dupont")


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.set_chunks("doc", "accueil", ("Intro.",))
    return repo


def version(repo, page):
    return OpenPage(repo)("doc", page).page.version


def crm(repo):
    return CreateCrm(repo)("doc", ACCUEIL, "Clients", 1, version(repo, ACCUEIL))


def jean(repo, **fields):
    crm(repo)
    return CreatePerson(repo)("doc", CRM, "Jean Dupont", fields)


def add(repo, author="laurent", **fields):
    base = {"direction": "OUT", "date": "2026-10-26", "title": "Appel pour une démo"}
    return AddAction(repo)("doc", JEAN, version(repo, JEAN), author=author, **{**base, **fields})


def test_a_crm_is_created_under_a_page_where_its_link_appears(repo):
    summary = crm(repo)

    assert summary.id == CRM
    assert Property("type", "crm") in OpenPage(repo)("doc", CRM).page.properties
    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources[1] == "[Clients](accueil/clients)"


def test_a_workspace_has_as_many_crms_as_wanted(repo):
    crm(repo)
    CreateCrm(repo)("doc", ACCUEIL, "Partenaires", 2, version(repo, ACCUEIL))

    assert OpenCrm(repo)("doc", PageId.parse("accueil/partenaires")).people == ()


def test_a_person_is_created_in_the_crm_with_its_fields_empty_ones_left_out(repo):
    summary = jean(repo, fonction="Responsable maintenance", email=" ", telephone="06 12 34 56 78")

    page = OpenPage(repo)("doc", JEAN).page
    assert summary.id == JEAN
    assert {(p.name, p.value) for p in page.properties} == {
        ("type", "crm-personne"), ("fonction", "Responsable maintenance"), ("telephone", "06 12 34 56 78"),
    }


def test_two_people_of_a_crm_do_not_have_the_same_name(repo):
    jean(repo)

    with pytest.raises(AlreadyExists):
        CreatePerson(repo)("doc", CRM, "jean dupont", {})


def test_a_person_is_created_only_in_a_crm(repo):
    with pytest.raises(NotACrm):
        CreatePerson(repo)("doc", ACCUEIL, "Jean Dupont", {})


def test_a_crm_has_no_other_sub_pages(repo):
    crm(repo)

    with pytest.raises(PageHasNoSubPages):
        CreateChildPage(repo)("doc", CRM, "Une page", 0, version(repo, CRM))


def test_the_crm_lists_its_people_with_their_company_and_latest_action(repo):
    jean(repo, fonction="Acheteur")
    add(repo, date="2026-10-01", title="Livre blanc envoyé")
    add(repo, direction="IN", date="2026-10-20", title="Demande de devis")
    CreatePerson(repo)("doc", CRM, "Marie Martin", {})

    people = OpenCrm(repo)("doc", CRM).people

    assert [(p.page.title, p.company, p.function) for p in people] == [
        ("Jean Dupont", "NODATA", "Acheteur"), ("Marie Martin", "NODATA", ""),
    ]
    assert people[0].latest.title == "Demande de devis"
    assert people[1].latest is None


def test_an_in_action_is_born_todo_signed_and_with_the_company_of_the_moment(repo):
    jean(repo)

    add(repo, direction="IN", status="Done", title="Demande de devis", channel="e-mail")

    assert OpenPerson(repo)("doc", JEAN).person.actions == (
        Action("IN", "TODO", "2026-10-26", "Demande de devis", "e-mail", "", "laurent", "NODATA"),
    )


def test_an_out_action_is_done_unless_another_status_is_chosen(repo):
    jean(repo)
    add(repo, date="2026-10-01")
    add(repo, status="WaitingFor", date="2026-10-02", title="Livre blanc envoyé")

    assert [(a.title, a.status) for a in OpenPerson(repo)("doc", JEAN).person.actions] == [
        ("Livre blanc envoyé", "WaitingFor"), ("Appel pour une démo", "Done"),
    ]


def test_an_action_is_updated_its_author_kept(repo):
    jean(repo)
    add(repo, author="laurent")

    UpdateAction(repo)("doc", JEAN, 0, version(repo, JEAN), direction="OUT", status="Cancel", date="2026-10-27",
                       title="Démo annulée", channel="appel", description="Plus tard.")

    assert OpenPerson(repo)("doc", JEAN).person.actions == (
        Action("OUT", "Cancel", "2026-10-27", "Démo annulée", "appel", "Plus tard.", "laurent", "NODATA"),
    )


def test_an_action_is_deleted(repo):
    jean(repo)
    add(repo)

    DeleteAction(repo)("doc", JEAN, 0, version(repo, JEAN))

    assert OpenPerson(repo)("doc", JEAN).person.actions == ()


def test_an_invalid_action_is_refused_and_nothing_written(repo):
    jean(repo)
    before = version(repo, JEAN)

    with pytest.raises(InvalidAction):
        add(repo, date="hier")
    assert version(repo, JEAN) == before


def test_a_person_changed_meanwhile_is_not_overwritten(repo):
    jean(repo)
    stale = version(repo, JEAN)
    add(repo)

    with pytest.raises(VersionConflict):
        AddAction(repo)("doc", JEAN, stale, direction="IN", date="2026-10-26", title="Devis", author="marie")


def test_notes_are_saved_and_the_actions_kept(repo):
    jean(repo)
    add(repo)

    SaveNotes(repo)("doc", JEAN, "Préfère être appelé le **matin**.", version(repo, JEAN))

    view = OpenPerson(repo)("doc", JEAN)
    assert view.person.notes == "Préfère être appelé le **matin**."
    assert len(view.person.actions) == 1
    assert view.notes_blocks


def test_the_person_view_gives_its_crm_and_its_company(repo):
    jean(repo)

    view = OpenPerson(repo)("doc", JEAN)

    assert (view.crm.id, view.crm.title, view.company) == (CRM, "Clients", "NODATA")


def test_only_a_person_opens_as_a_person(repo):
    crm(repo)

    with pytest.raises(NotAPerson):
        OpenPerson(repo)("doc", CRM)
    with pytest.raises(NotACrm):
        OpenCrm(repo)("doc", ACCUEIL)


def test_the_crm_gives_every_action_of_its_people_with_where_to_change_it(repo):
    jean(repo)
    add(repo, date="2026-10-01", title="Livre blanc envoyé")
    add(repo, direction="IN", date="2026-10-20", title="Demande de devis")
    marie = CreatePerson(repo)("doc", CRM, "Marie Martin", {})

    actions = OpenCrm(repo)("doc", CRM).actions

    assert [(a.person.title, a.index, a.action.title, a.action.status) for a in actions] == [
        ("Jean Dupont", 0, "Demande de devis", "TODO"), ("Jean Dupont", 1, "Livre blanc envoyé", "Done"),
    ]
    assert actions[0].version == version(repo, JEAN)
    assert marie.title == "Marie Martin"

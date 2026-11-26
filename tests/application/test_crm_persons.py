"""Plusieurs personnes par action : chacune avec son entreprise du moment ; on en donne et on en retire après coup ; la
fiche d'une personne montre les actions où elle est ; une personne qui change d'entreprise laisse l'ancienne aux actions
passées."""

from pathlib import Path

import pytest

from tests.fakes import FixedClock
from wiki.application.crm import (
    AddAction,
    ChangeCompany,
    CreateCompany,
    CreateCrm,
    CreatePerson,
    NewAction,
    OpenCompany,
    OpenCrm,
    OpenPerson,
)
from wiki.application.crm_person import AssignPersons, DeletePerson
from wiki.application.ports import VersionConflict
from wiki.application.reading import OpenPage
from wiki.domain.crm import NotAPerson
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ACCUEIL = PageId.parse("accueil")
CRM = PageId.parse("accueil/clients")
ACME = PageId.parse("accueil/clients/entreprises/acme")
GLOBEX = PageId.parse("accueil/clients/entreprises/globex")
JEAN = PageId.parse("accueil/clients/personnes/jean-dupont")
MARIE = PageId.parse("accueil/clients/personnes/marie-durand")
FILE = "doc/wiki/accueil/clients/actions/2026-10-26-demande-de-devis.md"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nIntro.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def repo(root):
    repository = FileSystemWorkspaceRepository(root)
    CreateCrm(repository)("doc", ACCUEIL, "Clients", 1, OpenPage(repository)("doc", ACCUEIL).page.version)
    CreateCompany(repository)("doc", CRM, "Acme", {})
    CreateCompany(repository)("doc", CRM, "Globex", {})
    CreatePerson(repository, FixedClock("2026-10-01"))("doc", CRM, "Jean Dupont", {}, ACME)
    CreatePerson(repository)("doc", CRM, "Marie Durand", {})  # NODATA
    return repository


def add(repo, persons=(JEAN, MARIE), **fields):
    base = {"direction": "", "date": "2026-10-26", "title": "Demande de devis", "persons": tuple(persons)}
    return AddAction(repo)("doc", CRM, NewAction(**{**base, **fields}), "laurent").id


def persons_of(repo, action_id):
    view = OpenCrm(repo)("doc", CRM)
    entry = next(a for a in view.actions if a.id == action_id)
    return [(p.page.title, p.company) for p in entry.persons]


def version(repo, page):
    return repo.get_page("doc", page).version


def test_an_action_is_added_with_several_persons_each_with_its_company_of_the_moment(repo, root):
    action = add(repo)

    assert "personnes: ['[[jean-dupont]] · [[acme]]', '[[marie-durand]]']\n" in (root / FILE).read_text(encoding="utf-8")
    assert persons_of(repo, action) == [("Jean Dupont", "Acme"), ("Marie Durand", "NODATA")]


def test_an_action_without_person_has_no_person_property(repo, root):
    add(repo, persons=())

    assert "personnes" not in (root / FILE).read_text(encoding="utf-8")


def test_a_person_given_twice_is_given_once(repo):
    assert persons_of(repo, add(repo, persons=(JEAN, JEAN))) == [("Jean Dupont", "Acme")]


def test_a_page_that_is_not_a_person_of_the_crm_cannot_be_given(repo):
    with pytest.raises(NotAPerson):
        add(repo, persons=(ACME,))


def test_a_person_is_given_with_her_company_of_that_moment_and_taken_away(repo):
    action = add(repo, persons=(JEAN,))
    assign = AssignPersons(repo)

    assign("doc", action, [JEAN, MARIE], version(repo, action))
    assert persons_of(repo, action) == [("Jean Dupont", "Acme"), ("Marie Durand", "NODATA")]

    assign("doc", action, [MARIE], version(repo, action))
    assert persons_of(repo, action) == [("Marie Durand", "NODATA")]

    assign("doc", action, [], version(repo, action))
    assert persons_of(repo, action) == []


def test_giving_the_persons_again_keeps_the_company_each_one_had_when_she_was_given(repo):
    action = add(repo, persons=(JEAN,))
    ChangeCompany(repo, FixedClock("2026-10-27"))("doc", JEAN, GLOBEX)

    AssignPersons(repo)("doc", action, [JEAN, MARIE], version(repo, action))

    assert persons_of(repo, action) == [("Jean Dupont", "Acme"), ("Marie Durand", "NODATA")]  # Jean reste chez Acme dans cette action


def test_the_persons_of_an_action_changed_meanwhile_are_not_overwritten(repo):
    action = add(repo)

    with pytest.raises(VersionConflict):
        AssignPersons(repo)("doc", action, [JEAN], "périmée")


def test_a_person_sheet_lists_the_actions_where_she_is_one_of_the_persons(repo):
    both = add(repo)
    alone = add(repo, persons=(MARIE,), title="Autre")

    assert [a.id for a in OpenPerson(repo)("doc", JEAN).actions] == [both]
    assert {a.id for a in OpenPerson(repo)("doc", MARIE).actions} == {both, alone}


def test_the_crm_counts_the_open_actions_of_each_of_its_persons(repo):
    add(repo)
    add(repo, persons=(MARIE,), title="Autre")

    counts = {line.page.title: line.open_actions for line in OpenCrm(repo)("doc", CRM).people}

    assert counts == {"Jean Dupont": 1, "Marie Durand": 2}


def test_a_company_sheet_shows_the_old_contacts_of_an_action_made_while_they_were_there(repo):
    add(repo, persons=(JEAN,))
    ChangeCompany(repo, FixedClock("2026-10-27"))("doc", JEAN, GLOBEX)

    view = OpenCompany(repo)("doc", ACME)

    assert [p.page.title for p in view.people] == []
    assert [(p.page.title, len(p.actions)) for p in view.former] == [("Jean Dupont", 1)]


def test_the_company_of_the_moment_stays_on_the_action_when_the_company_is_deleted(repo, root):
    from wiki.application.crm import DeleteCompany

    action = add(repo, persons=(JEAN,))

    DeleteCompany(repo, FixedClock("2026-10-27"))("doc", ACME)

    assert "'[[jean-dupont]] · [[acme]]'" in (root / FILE).read_text(encoding="utf-8")
    assert persons_of(repo, action) == [("Jean Dupont", "acme")]  # la page n'est plus là : le nom de sa page


def test_a_deleted_person_goes_to_the_trash_and_is_taken_away_from_each_of_her_actions_which_stay(repo, root):
    both = add(repo)
    alone = add(repo, persons=(JEAN,), title="Seule avec Jean")

    entry = DeletePerson(repo)("doc", JEAN)

    assert [e.title for e in repo.list_trash("doc")] == ["Jean Dupont"] and entry.title == "Jean Dupont"
    assert persons_of(repo, both) == [("Marie Durand", "NODATA")]
    assert persons_of(repo, alone) == []
    assert "jean-dupont" not in (root / FILE).read_text(encoding="utf-8")
    assert repo.pending_intents("doc") == []


def test_restoring_a_person_does_not_give_her_back_to_her_actions(repo):
    from wiki.application.trash import RestorePage

    action = add(repo, persons=(JEAN,))
    entry = DeletePerson(repo)("doc", JEAN)

    RestorePage(repo)("doc", entry.id)

    assert persons_of(repo, action) == []


def test_deleting_a_page_that_is_not_a_person_is_refused(repo):
    with pytest.raises(NotAPerson):
        DeletePerson(repo)("doc", ACME)


def test_deleting_a_person_through_the_trash_use_case_goes_the_same_way(repo):
    from wiki.application.trash import DeletePage

    action = add(repo, persons=(JEAN,))

    DeletePage(repo)("doc", JEAN)

    assert persons_of(repo, action) == []

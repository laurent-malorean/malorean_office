"""CRM : créer un CRM sous une page ; ses personnes et ses actions rangées chacune dans son dossier, une page par
fiche ; ajouter une action (IN, OUT) avec un statut, la modifier, l'envoyer à la corbeille. Chaque geste n'écrit qu'un
fichier (le dossier, s'il manque, naît avec la première fiche). Sur de vrais fichiers : une action est l'en-tête et le
texte de sa page."""

from pathlib import Path

import pytest

from tests.fakes import FixedClock

from wiki.application.crm import (
    AddAction,
    ChangeAction,
    ChangeCompany,
    CreateCompany,
    CreateCrm,
    CreatePerson,
    DeleteAction,
    DeleteCompany,
    NewAction,
    OpenCompany,
    OpenCrm,
    OpenPerson,
    SaveNotes,
    UpdateAction,
)
from datetime import datetime, timezone

from wiki.application.crm_day import OpenDay
from wiki.application.crm_history import ActionHistory
from wiki.application.crm_projects import ChangeProject, CreateProject, DeleteProject
from wiki.application.intents import FinishIntents
from wiki.application.ports import AlreadyExists, Version, VersionConflict
from wiki.application.reading import OpenPage
from wiki.application.trash import DeletePage, RestorePage
from wiki.application.writing import CreateChildPage
from wiki.application.crm_order import OrderActions
from wiki.domain.crm import PROJECT_COLORS, Action, ActionPerson, InvalidAction, InvalidProject, NotAProject, InvalidCompanyChange, NotACompany, NotACrm, NotAnAction, NotAPerson
from wiki.domain.card_body import Checklist, ChecklistItem
from wiki.domain.model import PageHasNoSubPages, PageId, Property
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ACCUEIL = PageId.parse("accueil")
CRM = PageId.parse("accueil/clients")
JEAN = PageId.parse("accueil/clients/personnes/jean-dupont")
DEVIS = PageId.parse("accueil/clients/actions/2026-10-26-demande-de-devis")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nIntro.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def repo(root):
    return FileSystemWorkspaceRepository(root)


def version(repo, page):
    return OpenPage(repo)("doc", page).page.version


def crm(repo):
    return CreateCrm(repo)("doc", ACCUEIL, "Clients", 1, version(repo, ACCUEIL))


def jean(repo, **fields):
    crm(repo)
    return CreatePerson(repo)("doc", CRM, "Jean Dupont", fields)


def add(repo, author="laurent", person=JEAN, **fields):
    """Une action du CRM ; person : sa personne (CRM : une action sans personne)."""
    base = {"direction": "IN", "date": "2026-10-26", "title": "Demande de devis", "persons": () if person == CRM else (person,)}
    return AddAction(repo)("doc", CRM if person == CRM else person.parent.parent, NewAction(**{**base, **fields}), author)


def test_a_crm_is_created_under_a_page_where_its_link_appears(repo, root):
    summary = crm(repo)

    assert summary.id == CRM
    assert Property("type", "crm") in OpenPage(repo)("doc", CRM).page.properties
    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources[1] == "[Clients](accueil/clients.md)"
    assert not (root / "doc/wiki/accueil/clients").exists()  # ses dossiers naissent avec leur première fiche


def test_a_person_is_created_in_the_people_folder_with_its_fields_empty_ones_left_out(repo, root):
    summary = jean(repo, fonction="Responsable maintenance", email=" ", telephone="06 12 34 56 78")

    assert summary.id == JEAN
    assert not (root / "doc/wiki/accueil/clients/personnes.md").exists()  # un dossier de fiches n'est pas une page
    assert (root / "doc/wiki/accueil/clients/personnes/jean-dupont.md").read_text(encoding="utf-8") == (
        "---\ntype: crm-personne\nfonction: Responsable maintenance\ntelephone: 06 12 34 56 78\n---\n# Jean Dupont\n"
    )


def test_two_people_of_a_crm_do_not_have_the_same_name(repo):
    jean(repo)

    with pytest.raises(AlreadyExists):
        CreatePerson(repo)("doc", CRM, "jean dupont", {})


def test_a_person_is_created_only_in_a_crm(repo):
    with pytest.raises(NotACrm):
        CreatePerson(repo)("doc", ACCUEIL, "Jean Dupont", {})


def test_a_crm_and_its_folders_have_no_other_sub_pages(repo):
    jean(repo)

    for page in (CRM, JEAN):
        with pytest.raises(PageHasNoSubPages):
            CreateChildPage(repo)("doc", page, "Une page", 0, version(repo, page))


def test_an_action_is_a_page_of_the_actions_folder(repo, root):
    jean(repo)

    summary = add(repo, status="Done", channel="e-mail", description="Pour **3** postes.")

    assert summary.id == DEVIS
    assert (root / "doc/wiki/accueil/clients/actions/2026-10-26-demande-de-devis.md").read_text(encoding="utf-8") == (
        "---\ntype: crm-action\npersonnes: ['[[jean-dupont]]']\nsens: IN\nstatut: TODO\n"
        "date: '2026-10-26'\ncanal: e-mail\nauteur: laurent\n---\n# Demande de devis\n\nPour **3** postes.\n"
    )


def test_two_actions_with_the_same_title_the_same_day_get_their_own_page(repo):
    jean(repo)

    first, second = add(repo), add(repo)

    assert (first.id, second.id) == (DEVIS, PageId.parse("accueil/clients/actions/2026-10-26-demande-de-devis-2"))


def test_an_out_action_is_done_unless_another_status_is_chosen(repo):
    jean(repo)
    add(repo, direction="OUT", date="2026-10-01", title="Appel")
    add(repo, direction="OUT", status="WaitingFor", date="2026-10-02", title="Livre blanc envoyé")

    assert [(e.action.title, e.action.status) for e in OpenPerson(repo)("doc", JEAN).actions] == [
        ("Livre blanc envoyé", "WaitingFor"), ("Appel", "Done"),
    ]


def test_the_person_sees_only_its_actions_open_first(repo):
    jean(repo)
    CreatePerson(repo)("doc", CRM, "Marie Martin", {})
    add(repo, direction="OUT", date="2026-10-20", title="Appel")
    add(repo, date="2026-10-01", title="Devis")
    add(repo, person=PageId.parse("accueil/clients/personnes/marie-martin"), title="Pour Marie")

    view = OpenPerson(repo)("doc", JEAN)

    assert [e.action.title for e in view.actions] == ["Devis", "Appel"]
    assert view.actions[0].action == Action("IN", "TODO", "2026-10-01", "Devis", "", "", "laurent", (ActionPerson("jean-dupont"),))
    assert (view.crm.id, view.crm.title, view.company) == (CRM, "Clients", "NODATA")


def test_an_action_is_updated_its_author_and_person_kept(repo):
    jean(repo)
    add(repo)

    UpdateAction(repo)("doc", DEVIS, version(repo, DEVIS),
                       Action("OUT", "Cancel", "2026-10-27", "Démo annulée", "appel", "Plus tard."))

    assert OpenPerson(repo)("doc", JEAN).actions[0].action == (
        Action("OUT", "Cancel", "2026-10-27", "Démo annulée", "appel", "Plus tard.", "laurent", (ActionPerson("jean-dupont"),))
    )


PREPARATION = (Checklist("Préparation", (ChecklistItem("Chiffrer", True), ChecklistItem("Relire"))),)


def test_an_action_is_added_with_its_checklists_apart_from_its_description(repo):
    jean(repo)
    add(repo, description="Pour 3 postes.", checklists=PREPARATION)

    action = OpenPerson(repo)("doc", JEAN).actions[0].action
    assert (action.description, action.checklists) == ("Pour 3 postes.", PREPARATION)


def test_an_action_update_replaces_the_checklists_when_given_and_keeps_them_otherwise(repo):
    jean(repo)
    add(repo, checklists=PREPARATION)
    other = (Checklist("Envoi", (ChecklistItem("Poster"),)),)

    UpdateAction(repo)("doc", DEVIS, version(repo, DEVIS), Action("IN", "TODO", "2026-10-26", "Devis"))
    assert OpenPerson(repo)("doc", JEAN).actions[0].action.checklists == PREPARATION

    UpdateAction(repo)("doc", DEVIS, version(repo, DEVIS), Action("IN", "TODO", "2026-10-26", "Devis"), other)
    assert OpenPerson(repo)("doc", JEAN).actions[0].action.checklists == other

    UpdateAction(repo)("doc", DEVIS, version(repo, DEVIS), Action("IN", "TODO", "2026-10-26", "Devis"), ())
    assert OpenPerson(repo)("doc", JEAN).actions[0].action.checklists == ()


def test_an_ai_change_keeps_the_checklists_of_the_action(repo):
    jean(repo)
    add(repo, description="Texte.", checklists=PREPARATION)

    ChangeAction(repo)("doc", DEVIS, status="Done")

    action = OpenPerson(repo)("doc", JEAN).actions[0].action
    assert (action.status, action.description, action.checklists) == ("Done", "Texte.", PREPARATION)


def test_an_action_changed_meanwhile_is_not_overwritten(repo):
    jean(repo)
    add(repo)
    stale = version(repo, DEVIS)
    UpdateAction(repo)("doc", DEVIS, stale, Action("IN", "Progress", "2026-10-26", "Devis"))

    with pytest.raises(VersionConflict):
        UpdateAction(repo)("doc", DEVIS, stale, Action("IN", "Done", "2026-10-26", "Devis"))


def test_an_action_is_sent_to_the_trash(repo):
    jean(repo)
    add(repo)

    DeleteAction(repo)("doc", DEVIS)

    assert OpenPerson(repo)("doc", JEAN).actions == ()


def test_an_invalid_action_is_refused_and_nothing_written(repo, root):
    jean(repo)

    with pytest.raises(InvalidAction):
        add(repo, date="hier")
    assert not (root / "doc/wiki/accueil/clients/actions").exists()


def test_an_action_made_unreadable_by_hand_is_left_out_not_breaking_the_crm(repo, root):
    jean(repo)
    add(repo)
    path = root / "doc/wiki/accueil/clients/actions/2026-10-26-demande-de-devis.md"
    path.write_text(path.read_text(encoding="utf-8").replace("sens: IN", "sens: PAR LA FENÊTRE"), encoding="utf-8")

    assert OpenPerson(repo)("doc", JEAN).actions == ()
    assert OpenCrm(repo)("doc", CRM).actions == ()


def test_notes_are_the_text_of_the_person(repo):
    jean(repo)

    SaveNotes(repo)("doc", JEAN, "Préfère être appelé le **matin**.", version(repo, JEAN))

    view = OpenPerson(repo)("doc", JEAN)
    assert view.notes == "Préfère être appelé le **matin**."
    assert view.notes_blocks


def test_the_crm_lists_its_people_and_all_their_actions(repo):
    jean(repo, fonction="Acheteur")
    add(repo, direction="OUT", date="2026-10-01", title="Livre blanc envoyé")
    add(repo, date="2026-10-20", title="Demande de devis")
    CreatePerson(repo)("doc", CRM, "Marie Martin", {})

    view = OpenCrm(repo)("doc", CRM)

    assert [(p.page.title, p.company, p.function) for p in view.people] == [
        ("Jean Dupont", "NODATA", "Acheteur"), ("Marie Martin", "NODATA", ""),
    ]
    assert [(e.action.title, e.persons[0].page.title) for e in view.actions] == [
        ("Demande de devis", "Jean Dupont"), ("Livre blanc envoyé", "Jean Dupont"),
    ]
    assert view.actions[0].version == version(repo, view.actions[0].id)


def test_a_workspace_has_as_many_crms_as_wanted(repo):
    crm(repo)
    CreateCrm(repo)("doc", ACCUEIL, "Partenaires", 2, version(repo, ACCUEIL))

    assert OpenCrm(repo)("doc", PageId.parse("accueil/partenaires")).people == ()


def test_only_a_person_opens_as_a_person_and_an_action_as_an_action(repo):
    jean(repo)

    with pytest.raises(NotAPerson):
        OpenPerson(repo)("doc", CRM)
    with pytest.raises(NotACrm):
        OpenCrm(repo)("doc", ACCUEIL)
    with pytest.raises(NotAnAction):
        UpdateAction(repo)("doc", JEAN, version(repo, JEAN), Action("IN", "TODO", "2026-10-26", "X"))


# --- Entreprises (livrable 48) ---

ACME = PageId.parse("accueil/clients/entreprises/acme")
GLOBEX = PageId.parse("accueil/clients/entreprises/globex")


def companies(repo):
    CreateCompany(repo)("doc", CRM, "Acme", {"secteur": "Industrie", "site": " "})
    CreateCompany(repo)("doc", CRM, "Globex", {})


def test_a_company_is_created_in_the_companies_folder_with_its_fields(repo, root):
    crm(repo)

    summary = CreateCompany(repo)("doc", CRM, "Acme", {"secteur": "Industrie", "site": " "})

    assert summary.id == ACME
    assert (root / "doc/wiki/accueil/clients/entreprises/acme.md").read_text(encoding="utf-8") == (
        "---\ntype: crm-entreprise\nsecteur: Industrie\n---\n# Acme\n"
    )
    with pytest.raises(AlreadyExists):
        CreateCompany(repo)("doc", CRM, "ACME", {})


def test_a_person_created_in_a_company_starts_its_career_there(repo, root):
    crm(repo)
    companies(repo)

    CreatePerson(repo, FixedClock("2026-10-26"))("doc", CRM, "Jean Dupont", {}, company=ACME)

    assert (root / "doc/wiki/accueil/clients/personnes/jean-dupont.md").read_text(encoding="utf-8") == (
        "---\ntype: crm-personne\nentreprise: '[[acme]]'\nparcours: ['[[acme]] · 2026-10-26 →']\n---\n# Jean Dupont\n"
    )
    view = OpenPerson(repo)("doc", JEAN)
    assert (view.company_id, view.company) == (ACME, "Acme")
    assert [(s.company, s.start, s.end) for s in view.career] == [("Acme", "2026-10-26", "")]


def test_a_person_changes_company_its_past_actions_keep_the_old_one(repo):
    jean(repo)
    companies(repo)
    ChangeCompany(repo)("doc", JEAN, ACME, "2024-01-10", version(repo, JEAN))
    add(repo, title="Devis chez Acme")

    ChangeCompany(repo)("doc", JEAN, GLOBEX, "2026-10-27", version(repo, JEAN))

    view = OpenPerson(repo)("doc", JEAN)
    assert view.company == "Globex"
    assert [(s.company, s.start, s.end) for s in view.career] == [
        ("Acme", "2024-01-10", "2026-10-27"), ("Globex", "2026-10-27", ""),
    ]
    assert view.actions[0].action.persons == (ActionPerson("jean-dupont", "acme"),)
    assert [(p.page.title, p.company) for p in view.actions[0].persons] == [("Jean Dupont", "Acme")]


def test_a_person_leaves_for_nodata_and_an_unknown_company_is_refused(repo):
    jean(repo)
    companies(repo)
    ChangeCompany(repo)("doc", JEAN, ACME, "2024-01-10", version(repo, JEAN))

    with pytest.raises(NotACompany):
        ChangeCompany(repo)("doc", JEAN, PageId.parse("accueil/clients/entreprises/inconnue"), "2026-01-01", version(repo, JEAN))
    with pytest.raises(InvalidCompanyChange):
        ChangeCompany(repo)("doc", JEAN, ACME, "2026-01-01", version(repo, JEAN))
    ChangeCompany(repo)("doc", JEAN, None, "2026-03-01", version(repo, JEAN))

    view = OpenPerson(repo)("doc", JEAN)
    assert (view.company_id, view.company) == (None, "NODATA")


def test_the_company_sheet_shows_its_people_with_their_10_latest_actions_and_its_former_contacts(repo):
    crm(repo)
    companies(repo)
    CreatePerson(repo, FixedClock("2024-01-10"))("doc", CRM, "Jean Dupont", {"fonction": "Acheteur"}, company=ACME)
    for day in range(1, 13):
        add(repo, direction="OUT", date=f"2026-09-{day:02d}", title=f"Appel {day}")
    CreatePerson(repo, FixedClock("2024-01-10"))("doc", CRM, "Marie Martin", {}, company=ACME)
    marie = PageId.parse("accueil/clients/personnes/marie-martin")
    add(repo, person=marie, date="2025-05-05", title="Chez Acme")
    ChangeCompany(repo)("doc", marie, GLOBEX, "2026-01-01", version(repo, marie))
    add(repo, person=marie, date="2026-02-02", title="Chez Globex")

    view = OpenCompany(repo)("doc", ACME)

    assert (view.page.title, view.fields["secteur"], view.crm.id) == ("Acme", "Industrie", CRM)
    assert [(p.page.title, p.function) for p in view.people] == [("Jean Dupont", "Acheteur")]
    assert [e.action.title for e in view.people[0].actions] == [f"Appel {day}" for day in range(12, 2, -1)]
    assert view.people[0].total == 12
    assert [(p.page.title, [e.action.title for e in p.actions]) for p in view.former] == [("Marie Martin", ["Chez Acme"])]


def test_the_crm_lists_its_companies_and_the_company_of_each_person(repo):
    crm(repo)
    companies(repo)
    CreatePerson(repo, FixedClock("2026-10-26"))("doc", CRM, "Jean Dupont", {}, company=GLOBEX)
    CreatePerson(repo)("doc", CRM, "Marie Martin", {})

    view = OpenCrm(repo)("doc", CRM)

    assert [c.title for c in view.companies] == ["Acme", "Globex"]
    assert [(p.page.title, p.company_id, p.company) for p in view.people] == [
        ("Jean Dupont", GLOBEX, "Globex"), ("Marie Martin", None, "NODATA"),
    ]


def test_a_known_email_is_reported_on_the_person_without_blocking(repo):
    jean(repo, email="jean@acme.fr")
    CreatePerson(repo)("doc", CRM, "Jean Doublon", {"email": "JEAN@acme.fr"})

    assert [p.title for p in OpenPerson(repo)("doc", JEAN).same_email] == ["Jean Doublon"]
    assert OpenPerson(repo)("doc", PageId.parse("accueil/clients/personnes/jean-doublon")).same_email[0].title == "Jean Dupont"


def test_company_notes_are_the_text_of_its_page(repo):
    crm(repo)
    companies(repo)

    SaveNotes(repo)("doc", ACME, "Client **historique**.", version(repo, ACME))

    assert OpenCompany(repo)("doc", ACME).notes == "Client **historique**."


# --- Gestes sur plusieurs fichiers (livrable 49) ---


def jean_at_acme(repo):
    crm(repo)
    companies(repo)
    CreatePerson(repo, FixedClock("2024-01-10"))("doc", CRM, "Jean Dupont", {}, company=ACME)
    CreatePerson(repo, FixedClock("2024-01-10"))("doc", CRM, "Marie Martin", {}, company=ACME)
    CreatePerson(repo, FixedClock("2024-01-10"))("doc", CRM, "Paul Globex", {}, company=GLOBEX)
    add(repo, title="Devis chez Acme")


def companies_of(repo):
    return {p.page.title: p.company for p in OpenCrm(repo)("doc", CRM).people}


def test_a_deleted_company_goes_to_the_trash_and_its_people_to_nodata(repo):
    jean_at_acme(repo)

    DeleteCompany(repo, FixedClock("2026-10-26"))("doc", ACME)

    assert companies_of(repo) == {"Jean Dupont": "NODATA", "Marie Martin": "NODATA", "Paul Globex": "Globex"}
    assert [(s.company, s.start, s.end) for s in OpenPerson(repo)("doc", JEAN).career] == [("acme", "2024-01-10", "2026-10-26")]
    assert [e.title for e in repo.list_trash("doc")] == ["Acme"]
    assert OpenPerson(repo)("doc", JEAN).actions[0].action.persons == (ActionPerson("jean-dupont", "acme"),)  # l'action garde l'entreprise du moment
    assert repo.pending_intents("doc") == []


def test_a_company_deleted_as_a_page_goes_the_same_way(repo):
    jean_at_acme(repo)

    DeletePage(repo)("doc", ACME)

    assert companies_of(repo)["Jean Dupont"] == "NODATA"


def test_an_interrupted_company_deletion_is_finished_at_the_next_launch(repo, root):
    jean_at_acme(repo)

    class StopsAfterOnePerson(type(repo)):
        writes = 0

        def write_typed(self, *args, **kwargs):
            type(self).writes += 1
            if type(self).writes == 2:
                raise SystemExit("arrêt du wiki")
            return super().write_typed(*args, **kwargs)

    stopping = StopsAfterOnePerson(root)
    with pytest.raises(SystemExit):
        DeleteCompany(stopping, FixedClock("2026-10-26"))("doc", ACME)
    restarted = FileSystemWorkspaceRepository(root)
    assert len(restarted.pending_intents("doc")) == 1

    FinishIntents(restarted)("doc")

    assert companies_of(restarted) == {"Jean Dupont": "NODATA", "Marie Martin": "NODATA", "Paul Globex": "Globex"}
    assert [e.title for e in restarted.list_trash("doc")] == ["Acme"]
    assert restarted.pending_intents("doc") == []


def test_a_restored_company_does_not_take_back_its_people(repo):
    jean_at_acme(repo)
    entry = DeleteCompany(repo, FixedClock("2026-10-26"))("doc", ACME)

    RestorePage(repo)("doc", entry.id)

    assert companies_of(repo)["Jean Dupont"] == "NODATA"
    assert [c.title for c in OpenCrm(repo)("doc", CRM).companies] == ["Acme", "Globex"]


def test_the_crm_counts_the_open_actions_of_each_person_and_of_the_whole_crm(repo):
    jean(repo)
    CreatePerson(repo)("doc", CRM, "Marie Martin", {})
    add(repo, direction="OUT", title="À rappeler", status="TODO")
    add(repo, direction="OUT", title="Attente", status="WaitingFor")
    add(repo, direction="OUT", title="Fait", status="Done")
    add(repo, direction="OUT", title="Abandonnée", status="Cancel")

    view = OpenCrm(repo)("doc", CRM)

    assert [(p.page.title, p.open_actions) for p in view.people] == [("Jean Dupont", 2), ("Marie Martin", 0)]
    assert view.open_actions == 2


def test_an_action_changes_only_what_is_given(repo):
    jean(repo)
    add(repo, direction="OUT", status="WaitingFor", channel="appel", description="Rappeler.")

    ChangeAction(repo)("doc", DEVIS, status="Done")

    assert OpenPerson(repo)("doc", JEAN).actions[0].action == (
        Action("OUT", "Done", "2026-10-26", "Demande de devis", "appel", "Rappeler.", "laurent", (ActionPerson("jean-dupont"),))
    )


def test_changing_an_action_on_the_version_of_the_moment_gives_the_new_version(repo):
    jean(repo)
    add(repo)

    new_version = ChangeAction(repo)("doc", DEVIS, title="Devis envoyé")

    assert new_version == version(repo, DEVIS)


def test_only_an_action_can_be_changed_as_an_action(repo):
    jean(repo)

    with pytest.raises(NotAnAction):
        ChangeAction(repo)("doc", JEAN, status="Done")


def test_an_action_added_without_a_date_is_dated_by_the_clock(repo):
    jean(repo)

    added = AddAction(repo, FixedClock("2026-10-27"))("doc", CRM, NewAction("OUT", "Appel", persons=(JEAN,)), "laurent")

    assert OpenPerson(repo)("doc", JEAN).actions[0].action.date == "2026-10-27"
    assert added.id.segments[-1] == "2026-10-27-appel"


def test_a_person_changes_company_by_default_the_day_of_the_clock_on_the_version_of_the_moment(repo):
    jean(repo)
    companies(repo)

    ChangeCompany(repo, FixedClock("2026-10-27"))("doc", JEAN, ACME)

    view = OpenPerson(repo)("doc", JEAN)
    assert (view.company, [(s.company, s.start) for s in view.career]) == ("Acme", [("Acme", "2026-10-27")])


def test_a_person_created_in_a_company_without_a_day_joins_it_the_day_of_the_clock(repo):
    crm(repo)
    companies(repo)

    CreatePerson(repo, FixedClock("2026-10-27"))("doc", CRM, "Jean Dupont", {}, company=ACME)

    assert [(s.company, s.start) for s in OpenPerson(repo)("doc", JEAN).career] == [("Acme", "2026-10-27")]


def test_a_deleted_company_closes_the_career_of_its_people_the_day_of_the_clock(repo):
    crm(repo)
    companies(repo)
    CreatePerson(repo, FixedClock("2024-01-10"))("doc", CRM, "Jean Dupont", {}, company=ACME)

    DeleteCompany(repo, FixedClock("2026-10-27"))("doc", ACME)

    assert [(s.company, s.start, s.end) for s in OpenPerson(repo)("doc", JEAN).career] == [("acme", "2024-01-10", "2026-10-27")]


# --- Les projets : un nom, une couleur parmi 10 (que plusieurs projets peuvent partager) ; une action en a un, ou aucun ---

SITE = PageId.parse("accueil/clients/projets/refonte-du-site")
MOBILE = PageId.parse("accueil/clients/projets/site-mobile")
SITE_FILE = "doc/wiki/accueil/clients/projets/refonte-du-site.md"


def projects(repo):
    if not repo.page_exists("doc", CRM):
        crm(repo)
    CreateProject(repo)("doc", CRM, "Refonte du site")
    CreateProject(repo)("doc", CRM, "Site mobile")


def project_names(repo):
    return [(p.page.title, p.color) for p in OpenCrm(repo)("doc", CRM).projects]


def test_a_project_is_created_in_the_projects_folder_with_the_least_used_color(repo, root):
    crm(repo)

    summary = CreateProject(repo)("doc", CRM, "Refonte du site")

    assert summary.id == SITE
    assert (root / SITE_FILE).read_text(encoding="utf-8") == "---\ntype: crm-projet\ncouleur: rouge\n---\n# Refonte du site\n"
    CreateProject(repo)("doc", CRM, "Site mobile")
    assert project_names(repo) == [("Refonte du site", "rouge"), ("Site mobile", "orange")]
    with pytest.raises(AlreadyExists):
        CreateProject(repo)("doc", CRM, "REFONTE DU SITE")


def test_projects_can_share_a_color_but_it_must_be_one_of_the_palette(repo):
    crm(repo)
    CreateProject(repo)("doc", CRM, "Refonte du site", "bleu")
    CreateProject(repo)("doc", CRM, "Site mobile", "bleu")
    with pytest.raises(InvalidProject, match="couleur"):
        CreateProject(repo)("doc", CRM, "Salon", "fuchsiaa")

    assert project_names(repo) == [("Refonte du site", "bleu"), ("Site mobile", "bleu")]  # rien n'a été créé par le refus


def test_a_crm_has_no_limit_of_projects_and_colors_come_round_again(repo):
    crm(repo)
    for number in range(10, 22):
        CreateProject(repo)("doc", CRM, f"Projet {number}")

    colors = [color for _, color in project_names(repo)]
    assert colors[:10] == list(PROJECT_COLORS) and colors[10:] == list(PROJECT_COLORS[:2])


def test_a_project_with_a_color_removed_from_the_palette_is_listed_with_the_closest(repo, root):
    projects(repo)
    path = root / SITE_FILE
    path.write_text(path.read_text(encoding="utf-8").replace("couleur: rouge", "couleur: corail"), encoding="utf-8")

    assert [(p.page.title, p.color) for p in OpenCrm(repo)("doc", CRM).projects][0] == ("Refonte du site", "rouge")


def test_two_crms_have_their_own_colors(repo):
    projects(repo)
    other = CreateCrm(repo)("doc", ACCUEIL, "Partenaires", 2, version(repo, ACCUEIL))

    CreateProject(repo)("doc", other.id, "Salon")

    assert [(p.page.title, p.color) for p in OpenCrm(repo)("doc", other.id).projects] == [("Salon", "rouge")]


def test_a_project_is_renamed_and_recolored_in_one_version(repo, root):
    projects(repo)

    new_version = ChangeProject(repo)("doc", SITE, version(repo, SITE), title="Refonte 2027", color="bleu")

    assert new_version == version(repo, SITE)
    assert (root / SITE_FILE).read_text(encoding="utf-8") == "---\ntype: crm-projet\ncouleur: bleu\n---\n# Refonte 2027\n"
    assert project_names(repo) == [("Refonte 2027", "bleu"), ("Site mobile", "orange")]


def test_a_project_can_take_the_color_of_another(repo):
    projects(repo)

    ChangeProject(repo)("doc", MOBILE, version(repo, MOBILE), color="rouge")

    assert project_names(repo) == [("Refonte du site", "rouge"), ("Site mobile", "rouge")]


def test_a_project_changed_meanwhile_is_not_overwritten_and_only_a_project_changes(repo):
    jean(repo)
    projects(repo)

    with pytest.raises(VersionConflict):
        ChangeProject(repo)("doc", SITE, "périmée", title="X")
    with pytest.raises(NotAProject):
        ChangeProject(repo)("doc", JEAN, version(repo, JEAN), title="X")


def test_an_action_is_given_a_project_of_its_crm_or_none(repo, root):
    jean(repo)
    projects(repo)

    add(repo, project=SITE)

    text = (root / "doc/wiki/accueil/clients/actions/2026-10-26-demande-de-devis.md").read_text(encoding="utf-8")
    assert "projet: '[[refonte-du-site]]'" in text
    assert OpenCrm(repo)("doc", CRM).actions[0].action.project == "refonte-du-site"
    with pytest.raises(NotAProject):
        add(repo, title="Autre", project=JEAN)  # une personne n'est pas un projet
    other = CreateCrm(repo)("doc", ACCUEIL, "Partenaires", 2, version(repo, ACCUEIL))
    CreateProject(repo)("doc", other.id, "Hors CRM")
    with pytest.raises(NotAProject):
        add(repo, title="Autre", project=PageId.parse("accueil/partenaires/projets/hors-crm"))  # le projet d'un autre CRM


def test_the_project_of_an_action_is_changed_or_removed(repo):
    jean(repo)
    projects(repo)
    add(repo)

    UpdateAction(repo)("doc", DEVIS, version(repo, DEVIS), Action("IN", "TODO", "2026-10-26", "Demande de devis", project="site-mobile"))
    assert OpenCrm(repo)("doc", CRM).actions[0].action.project == "site-mobile"
    with pytest.raises(NotAProject):
        UpdateAction(repo)("doc", DEVIS, version(repo, DEVIS), Action("IN", "TODO", "2026-10-26", "Demande de devis", project="inconnu"))
    UpdateAction(repo)("doc", DEVIS, version(repo, DEVIS), Action("IN", "TODO", "2026-10-26", "Demande de devis"))

    assert OpenCrm(repo)("doc", CRM).actions[0].action.project == ""


def three_actions(repo):
    jean(repo)
    projects(repo)
    add(repo, title="A", project=SITE)
    add(repo, title="B", project=SITE)
    add(repo, title="C", project=MOBILE)


def projects_of_actions(repo):
    return {e.action.title: e.action.project for e in OpenCrm(repo)("doc", CRM).actions}


def test_deleting_a_project_frees_its_actions_and_sends_it_to_the_trash(repo):
    three_actions(repo)

    DeleteProject(repo)("doc", SITE)

    assert projects_of_actions(repo) == {"A": "", "B": "", "C": "site-mobile"}
    assert project_names(repo) == [("Site mobile", "orange")]
    assert [e.title for e in repo.list_trash("doc")] == ["Refonte du site"]
    assert repo.pending_intents("doc") == []


def test_a_project_deleted_as_a_page_goes_the_same_way(repo):
    three_actions(repo)

    DeletePage(repo)("doc", SITE)

    assert projects_of_actions(repo) == {"A": "", "B": "", "C": "site-mobile"}


def test_an_interrupted_project_deletion_is_finished_at_the_next_launch(repo, root):
    three_actions(repo)

    class StopsAfterOneAction(type(repo)):
        writes = 0

        def write_typed(self, *args, **kwargs):
            type(self).writes += 1
            if type(self).writes == 2:
                raise SystemExit("arrêt du wiki")
            return super().write_typed(*args, **kwargs)

    stopping = StopsAfterOneAction(root)
    with pytest.raises(SystemExit):
        DeleteProject(stopping)("doc", SITE)
    restarted = FileSystemWorkspaceRepository(root)
    assert len(restarted.pending_intents("doc")) == 1

    FinishIntents(restarted)("doc")

    assert projects_of_actions(restarted) == {"A": "", "B": "", "C": "site-mobile"}
    assert [e.title for e in restarted.list_trash("doc")] == ["Refonte du site"]
    assert restarted.pending_intents("doc") == []


def test_a_restored_project_does_not_take_back_its_actions(repo):
    three_actions(repo)
    entry = DeleteProject(repo)("doc", SITE)

    RestorePage(repo)("doc", entry.id)

    assert projects_of_actions(repo) == {"A": "", "B": "", "C": "site-mobile"}
    assert project_names(repo) == [("Refonte du site", "rouge"), ("Site mobile", "orange")]


# --- Ma journée : les actions en retard et à faire aujourd'hui de tous les CRM du workspace ---


def test_my_day_lists_late_then_due_today_actions_of_every_crm_and_nothing_else(repo):
    jean(repo)
    add(repo, title="Vieille", date="2026-10-20")
    add(repo, title="Hier", date="2026-10-26", status="Progress")
    add(repo, title="Du jour", date="2026-10-27")
    add(repo, title="Demain", date="2026-10-28")
    add(repo, title="Finie", date="2026-10-01", direction="OUT", status="Done")
    CreateCrm(repo)("doc", ACCUEIL, "Fournisseurs", 2, version(repo, ACCUEIL))
    CreatePerson(repo)("doc", PageId.parse("accueil/fournisseurs"), "Paul Martin", {})
    add(repo, person=PageId.parse("accueil/fournisseurs/personnes/paul-martin"), title="Relance", date="2026-10-25")
    CreateCrm(repo)("doc", ACCUEIL, "Vide", 3, version(repo, ACCUEIL))

    day = OpenDay(repo, FixedClock("2026-10-27"))("doc")

    assert day.today == "2026-10-27"
    assert [(c.page.title, [(a.entry.action.title, a.late_days) for a in c.actions]) for c in day.crms] == [
        ("Clients", [("Vieille", 7), ("Hier", 1), ("Du jour", 0)]),
        ("Fournisseurs", [("Relance", 2)]),
    ]
    assert [a.entry.action.title for c in day.crms for a in c.actions if a.due_today] == ["Du jour"]


# --- Historique d'une action : les changements de statut et de date, tirés des versions de sa page ---


class FakeHistory:
    """Trois versions de la page de l'action : créée en TODO, passée en Progress, puis Done et reportée."""

    def __init__(self):
        head = "---\ntitle: Demande de devis\ntype: crm-action\npersonne: '[[jean-dupont]]'\nsens: IN\nstatut: {}\ndate: '{}'\nauteur: {}\n---\n{}"
        self.texts = {
            "v1": head.format("TODO", "2026-10-20", "laurent", ""),
            "v2": head.format("Progress", "2026-10-20", "laurent", "Description ajoutée.\n"),
            "v3": head.format("Done", "2026-10-27", "laurent", "Description ajoutée.\n"),
        }
        at = lambda h: datetime(2026, 10, 27, h, 0, tzinfo=timezone.utc)  # noqa: E731
        self.list = [Version("v3", at(11), "clé chatgpt", "m"), Version("v2", at(10), "laurent", "m"), Version("v1", at(9), "laurent", "m")]

    def versions(self, workspace, page_id, limit=100):
        return self.list

    def page_at(self, workspace, page_id, version_id):
        return self.texts[version_id]


def test_an_action_history_lists_creation_then_each_status_or_date_change_most_recent_first(repo):
    jean(repo)
    add(repo)

    lines = ActionHistory(repo, FakeHistory())("doc", DEVIS)

    assert [(c.author, c.field, c.before, c.after) for c in lines] == [
        ("clé chatgpt", "status", "Progress", "Done"),
        ("clé chatgpt", "date", "2026-10-20", "2026-10-27"),
        ("laurent", "status", "TODO", "Progress"),
        ("laurent", "created", "", "TODO · 2026-10-20"),
    ]
    assert lines[0].when == datetime(2026, 10, 27, 11, 0, tzinfo=timezone.utc)


def test_the_history_of_a_page_that_is_not_an_action_is_refused(repo):
    jean(repo)

    with pytest.raises(NotAnAction):
        ActionHistory(repo, FakeHistory())("doc", JEAN)


def test_an_action_update_replaces_the_comments_when_given_and_keeps_them_when_not(repo):
    from wiki.domain.card_body import Comment

    jean(repo)
    add(repo)
    plain = Action("IN", "TODO", "2026-10-26", "Devis")
    update = UpdateAction(repo)

    update("doc", DEVIS, version(repo, DEVIS), plain, comments=(Comment("2026-11-02 09:30", "Relancé"),))
    kept = (Comment("2026-11-02 09:30", "Relancé"),)
    assert OpenPerson(repo)("doc", JEAN).actions[0].action.comments == kept

    update("doc", DEVIS, version(repo, DEVIS), plain)
    assert OpenPerson(repo)("doc", JEAN).actions[0].action.comments == kept


def test_a_comment_written_in_the_markdown_of_an_action_is_kept_as_written(repo):
    from wiki.application.writing import SavePageSource
    from wiki.domain.card_body import Comment

    jean(repo)
    add(repo)
    source = repo.read_source("doc", DEVIS)
    written = source.markdown.rstrip("\n") + "\n\n#### Commentaires\n- 2026-11-02 09:30 · Écrit par une IA\n"

    SavePageSource(repo)("doc", DEVIS, written, version(repo, DEVIS))

    assert OpenPerson(repo)("doc", JEAN).actions[0].action.comments == (Comment("2026-11-02 09:30", "Écrit par une IA"),)


def test_the_actions_of_a_column_are_ranked_in_the_order_given_and_a_status_change_clears_the_rank(repo):
    jean(repo)
    ids = [add(repo, title=title, direction="OUT", status="TODO").id for title in ("Premier", "Deuxième", "Troisième")]

    OrderActions(repo)("doc", CRM, [ids[2], ids[0], ids[1]])

    ranks = {a.action.title: a.action.rank for a in OpenPerson(repo)("doc", JEAN).actions}
    assert ranks == {"Troisième": 1, "Premier": 2, "Deuxième": 3}

    UpdateAction(repo)("doc", ids[0], version(repo, ids[0]), Action("OUT", "Progress", "2026-10-26", "Premier"))
    assert {a.action.title: a.action.rank for a in OpenPerson(repo)("doc", JEAN).actions}["Premier"] is None


def test_ordering_leaves_an_action_alone_when_its_rank_does_not_change_and_refuses_what_is_not_an_action_of_the_crm(repo):
    jean(repo)
    first = add(repo, title="Premier").id
    OrderActions(repo)("doc", CRM, [first])
    before = version(repo, first)

    OrderActions(repo)("doc", CRM, [first])

    assert version(repo, first) == before  # rien réécrit
    with pytest.raises(NotAnAction):
        OrderActions(repo)("doc", CRM, [JEAN])
    with pytest.raises(NotAnAction):
        OrderActions(repo)("doc", PageId.parse("accueil/autre"), [first])


def test_the_page_of_an_action_is_checked_once_for_every_use_case_that_needs_one(repo):
    from wiki.application.crm_common import action_page

    jean(repo)
    action = add(repo).id

    assert action_page(repo, "doc", action).id == action
    with pytest.raises(NotAnAction, match="n'est pas une action"):
        action_page(repo, "doc", JEAN)


# --- La personne d'une action est facultative ---


def test_an_action_can_be_added_to_the_crm_itself_without_any_person(repo):
    from wiki.application.crm import OpenCrm

    jean(repo)
    summary = AddAction(repo)("doc", CRM, NewAction(direction="OUT", title="Préparer la démo", date="2026-11-02"), "laurent")

    view = OpenCrm(repo)("doc", CRM)
    (entry,) = view.actions
    assert entry.id == summary.id
    assert (entry.persons, entry.action.persons, entry.action.author) == ((), (), "laurent")
    assert OpenPerson(repo)("doc", JEAN).actions == ()  # elle n'est à personne


def test_an_action_gets_a_person_later_or_loses_it_and_takes_that_persons_company(repo):
    from wiki.application.crm_person import AssignPersons

    crm(repo)
    companies(repo)
    CreatePerson(repo, FixedClock("2024-01-10"))("doc", CRM, "Jean Dupont", {}, company=ACME)
    action = AddAction(repo)("doc", CRM, NewAction(direction="OUT", title="Préparer la démo"), "laurent").id

    AssignPersons(repo)("doc", action, [JEAN], version(repo, action))
    given = OpenPerson(repo)("doc", JEAN).actions[0].action
    assert given.persons == (ActionPerson("jean-dupont", "acme"),)

    AssignPersons(repo)("doc", action, [], version(repo, action))
    assert OpenPerson(repo)("doc", JEAN).actions == ()
    with pytest.raises(NotAPerson):
        AssignPersons(repo)("doc", action, [CRM], version(repo, action))  # une page qui n'est pas une personne


# --- Les étapes d'un CRM : ses colonnes entre TODO et Done ---


def statuses(repo):
    return OpenCrm(repo)("doc", CRM).statuses


def status_of(repo, action_id):
    return next(e.action.status for e in OpenCrm(repo)("doc", CRM).actions if e.id == action_id)


def test_a_crm_starts_with_progress_and_waiting_for_as_its_steps(repo):
    crm(repo)

    assert statuses(repo) == ("TODO", "Progress", "WaitingFor", "Done", "Cancel")


def test_steps_are_added_and_reordered_and_the_statuses_follow(repo):
    from wiki.application.crm_steps import ChangeSteps
    from wiki.domain.board_columns import ColumnChange

    crm(repo)

    ChangeSteps(repo)("doc", CRM, [ColumnChange("À chiffrer"), ColumnChange("WaitingFor", "WaitingFor"), ColumnChange("Progress", "Progress")])

    assert statuses(repo) == ("TODO", "À chiffrer", "WaitingFor", "Progress", "Done", "Cancel")


def test_a_renamed_step_takes_its_actions_with_it(repo):
    from wiki.application.crm_steps import ChangeSteps
    from wiki.domain.board_columns import ColumnChange

    jean(repo)
    action = add(repo, direction="OUT", status="Progress").id

    ChangeSteps(repo)("doc", CRM, [ColumnChange("En cours", "Progress"), ColumnChange("WaitingFor", "WaitingFor")])

    assert status_of(repo, action) == "En cours"
    assert statuses(repo) == ("TODO", "En cours", "WaitingFor", "Done", "Cancel")


def test_a_removed_step_sends_its_actions_back_to_todo_and_forgets_their_hand_made_place(repo):
    from wiki.application.crm_order import OrderActions
    from wiki.application.crm_steps import ChangeSteps
    from wiki.domain.board_columns import ColumnChange

    jean(repo)
    action = add(repo, direction="OUT", status="WaitingFor").id
    OrderActions(repo)("doc", CRM, [action])

    ChangeSteps(repo)("doc", CRM, [ColumnChange("Progress", "Progress")])

    assert status_of(repo, action) == "TODO"
    assert next(e.action.rank for e in OpenCrm(repo)("doc", CRM).actions) is None


def test_bad_steps_are_refused_and_nothing_changes(repo):
    from wiki.application.crm_steps import ChangeSteps
    from wiki.domain.board_columns import ColumnChange
    from wiki.domain.crm import InvalidSteps

    jean(repo)
    action = add(repo, direction="OUT", status="Progress").id

    with pytest.raises(InvalidSteps):
        ChangeSteps(repo)("doc", CRM, [ColumnChange("Done"), ColumnChange("Autre", "Progress")])

    assert statuses(repo) == ("TODO", "Progress", "WaitingFor", "Done", "Cancel")
    assert status_of(repo, action) == "Progress"


def test_an_action_takes_a_step_of_its_crm_and_no_other_status(repo):
    from wiki.application.crm_steps import ChangeSteps
    from wiki.domain.board_columns import ColumnChange

    jean(repo)
    ChangeSteps(repo)("doc", CRM, [ColumnChange("Devis envoyé")])

    action = add(repo, direction="OUT", status="Devis envoyé").id
    assert status_of(repo, action) == "Devis envoyé"
    with pytest.raises(InvalidAction, match="statut inconnu"):
        add(repo, direction="OUT", status="Progress", title="Autre")  # Progress n'est plus une étape de ce CRM
    with pytest.raises(InvalidAction, match="statut inconnu"):
        UpdateAction(repo)("doc", action, version(repo, action), Action("OUT", "Inventé", "2026-10-26", "Demande de devis"))


def test_an_interrupted_change_of_steps_is_finished_at_the_next_start(repo, root):
    import json

    from wiki.application.crm_steps import CHANGE_STEPS

    jean(repo)
    action = add(repo, direction="OUT", status="Progress").id
    intent = {"geste": CHANGE_STEPS, "crm": str(CRM), "retirees": json.dumps(["WaitingFor"]),
              "etapes": json.dumps([{"name": "En cours", "was": "Progress"}])}
    repo.note_intent("doc", intent)  # noté, puis le wiki s'arrête avant d'avoir rien fait

    restarted = FileSystemWorkspaceRepository(root)
    FinishIntents(restarted)("doc")

    assert OpenCrm(restarted)("doc", CRM).statuses == ("TODO", "En cours", "Done", "Cancel")
    assert next(e.action.status for e in OpenCrm(restarted)("doc", CRM).actions if e.id == action) == "En cours"


def test_an_action_whose_status_is_no_longer_a_step_of_its_crm_is_still_listed(repo, root):
    jean(repo)
    add(repo, direction="OUT", status="Progress")
    path = root / "doc/wiki/accueil/clients/actions/2026-10-26-demande-de-devis.md"
    path.write_text(path.read_text(encoding="utf-8").replace("statut: Progress", "statut: Étape disparue"), encoding="utf-8")

    (entry,) = OpenCrm(repo)("doc", CRM).actions
    assert entry.action.status == "Étape disparue"  # l'écran la range dans la première colonne : elle ne disparaît pas


def test_an_action_without_direction_is_born_in_the_chosen_status_and_gets_one_later(repo, root):
    jean(repo)
    summary = add(repo, direction="", status="Progress")
    page = root / "doc/wiki/accueil/clients/actions/2026-10-26-demande-de-devis.md"
    assert "sens:" not in page.read_text(encoding="utf-8")
    assert "statut: Progress" in page.read_text(encoding="utf-8")

    ChangeAction(repo)("doc", summary.id, direction="IN")
    assert "sens: IN" in page.read_text(encoding="utf-8")
    ChangeAction(repo)("doc", summary.id, direction="")
    assert "sens:" not in page.read_text(encoding="utf-8")


def test_an_action_gets_a_color_at_creation_changes_it_and_loses_it(repo, root):
    jean(repo)
    summary = add(repo, color="rose")
    page = root / "doc/wiki/accueil/clients/actions/2026-10-26-demande-de-devis.md"
    assert "couleur: rose" in page.read_text(encoding="utf-8")

    ChangeAction(repo)("doc", summary.id, color="bleu")
    assert "couleur: bleu" in page.read_text(encoding="utf-8")
    ChangeAction(repo)("doc", summary.id, color="")
    assert "couleur:" not in page.read_text(encoding="utf-8")


def test_an_action_gets_tags_at_creation_and_changes_them(repo, root):
    jean(repo)
    summary = add(repo, tags=("Urgent", "Démo"))
    page = root / "doc/wiki/accueil/clients/actions/2026-10-26-demande-de-devis.md"
    assert "tags: [Urgent, Démo]" in page.read_text(encoding="utf-8")

    ChangeAction(repo)("doc", summary.id, tags=["Démo"])
    assert "tags: [Démo]" in page.read_text(encoding="utf-8")
    ChangeAction(repo)("doc", summary.id, tags=[])
    assert "tags:" not in page.read_text(encoding="utf-8")

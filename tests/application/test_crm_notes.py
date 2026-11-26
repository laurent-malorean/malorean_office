"""Les notes liées d'une action : on les donne à la création et en modifiant l'action ; le CRM les montre avec la page de chaque
note (une note absente du workspace reste une note liée, sans page)."""

from pathlib import Path

import pytest

from wiki.application.crm import AddAction, ChangeAction, CreateCrm, NewAction, OpenCrm, UpdateAction
from wiki.application.reading import OpenPage
from wiki.domain.crm import Action
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ACCUEIL = PageId.parse("accueil")
CRM = PageId.parse("accueil/clients")
FILE = "doc/wiki/accueil/clients/actions/2026-11-24-devis.md"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki/accueil").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nIntro.\n", encoding="utf-8")
    (tmp_path / "doc/wiki/accueil/cahier.md").write_text("---\ntitle: Cahier des charges\n---\nTexte.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def repo(root):
    repository = FileSystemWorkspaceRepository(root)
    CreateCrm(repository)("doc", ACCUEIL, "Clients", 1, OpenPage(repository)("doc", ACCUEIL).page.version)
    return repository


def notes_of(repo, action_id):
    entry = next(a for a in OpenCrm(repo)("doc", CRM).actions if a.id == action_id)
    return [(n.title, n.page) for n in entry.notes]


def test_an_action_is_added_with_linked_notes_and_the_crm_gives_the_page_of_each(repo, root):
    action = AddAction(repo)("doc", CRM, NewAction("Devis", date="2026-11-24", notes=("Cahier des charges", "Note absente"))).id

    assert "notes: ['[[Cahier des charges]]', '[[Note absente]]']\n" in (root / FILE).read_text(encoding="utf-8")
    assert notes_of(repo, action) == [("Cahier des charges", PageId.parse("accueil/cahier")), ("Note absente", None)]


def test_the_title_of_a_note_is_found_without_counting_capitals_nor_accents(repo):
    action = AddAction(repo)("doc", CRM, NewAction("Devis", date="2026-11-24", notes=("CAHIER des charges",))).id

    assert notes_of(repo, action) == [("CAHIER des charges", PageId.parse("accueil/cahier"))]


def test_the_linked_notes_change_with_the_action_and_stay_when_not_given(repo):
    action = AddAction(repo)("doc", CRM, NewAction("Devis", date="2026-11-24", notes=("Cahier des charges",))).id
    version = repo.get_page("doc", action).version

    UpdateAction(repo)("doc", action, version, Action("TODO", "2026-11-24", "Devis", notes=("Plan",)))
    assert notes_of(repo, action) == [("Plan", None)]

    ChangeAction(repo)("doc", action, title="Devis 2")  # sans « notes » : inchangées
    assert notes_of(repo, action) == [("Plan", None)]
    ChangeAction(repo)("doc", action, notes=[])
    assert notes_of(repo, action) == []

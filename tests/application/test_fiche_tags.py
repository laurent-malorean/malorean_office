"""Les tags du CRM, d'une entreprise, d'une personne et d'un projet : une liste `tags: [a, b]` dans leur page, écrite seulement s'il y en
a au moins un ; un geste ne change que cette propriété."""

from pathlib import Path

import pytest

from wiki.application.crm import CreateCompany, CreateCrm, CreatePerson, OpenCompany, OpenCrm, OpenPerson
from wiki.application.crm_projects import CreateProject
from wiki.application.crm_tags import ChangeTags
from wiki.application.ports import VersionConflict
from wiki.application.reading import OpenPage
from wiki.domain.model import InvalidProperty, PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ACCUEIL = PageId.parse("accueil")
CRM = PageId.parse("accueil/clients")
ACME = PageId.parse("accueil/clients/entreprises/acme")
JEAN = PageId.parse("accueil/clients/personnes/jean-dupont")
SITE = PageId.parse("accueil/clients/projets/site")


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
    CreatePerson(repository)("doc", CRM, "Jean Dupont", {})
    CreateProject(repository)("doc", CRM, "Site")
    return repository


def version(repo, page):
    return repo.get_page("doc", page).version


def file_of(root, page):
    return (root / "doc" / "wiki" / f"{page}.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("page", [CRM, ACME, JEAN, SITE], ids=["crm", "entreprise", "personne", "projet"])
def test_tags_are_written_as_a_list_and_removed_when_there_are_none(repo, root, page):
    ChangeTags(repo)("doc", page, ["Client", "client", " Historique "], version(repo, page))

    assert "tags: [Client, Historique]\n" in file_of(root, page)

    ChangeTags(repo)("doc", page, [], version(repo, page))
    assert "tags" not in file_of(root, page)


def test_the_views_give_the_tags_of_each_fiche(repo):
    for page in (CRM, ACME, JEAN, SITE):
        ChangeTags(repo)("doc", page, ["x", "y"], version(repo, page))

    crm = OpenCrm(repo)("doc", CRM)

    assert crm.tags == ("x", "y")
    assert [p.tags for p in crm.people] == [("x", "y")]
    assert crm.company_tags == {str(ACME): ("x", "y")}
    assert [p.tags for p in crm.projects] == [("x", "y")]
    assert OpenPerson(repo)("doc", JEAN).tags == ("x", "y")
    assert OpenCompany(repo)("doc", ACME).tags == ("x", "y")


def test_a_gesture_changes_only_the_tags_line(repo, root):
    before = file_of(root, ACME)

    ChangeTags(repo)("doc", ACME, ["Client"], version(repo, ACME))

    assert file_of(root, ACME) == before.replace("type: crm-entreprise\n", "type: crm-entreprise\ntags: [Client]\n")


def test_tags_changed_meanwhile_are_not_overwritten(repo):
    with pytest.raises(VersionConflict):
        ChangeTags(repo)("doc", ACME, ["x"], "périmée")


def test_only_a_fiche_of_a_crm_takes_tags_and_a_tag_has_no_comma(repo):
    ChangeCompany = ChangeTags(repo)
    with pytest.raises(InvalidProperty):
        ChangeCompany("doc", ACCUEIL, ["x"], version(repo, ACCUEIL))
    with pytest.raises(InvalidProperty):
        ChangeCompany("doc", ACME, ["a, b"], version(repo, ACME))

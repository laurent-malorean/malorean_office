import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.ports import PageNotFound
from wiki.application.use_cases import ListWorkspaces, OpenPage
from wiki.domain.model import PageId, PageSummary


@pytest.fixture
def repo() -> InMemoryWorkspaceRepository:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil", "Bienvenue.")
    repo.add_page("doc", "accueil/architecture", "Architecture")
    repo.add_page("doc", "accueil/architecture/api", "API")
    repo.add_page("doc", "accueil/glossaire", "Glossaire")
    repo.add_page("notes", "index", "Notes")
    return repo


def summary(page_id: str, title: str) -> PageSummary:
    return PageSummary(PageId.parse(page_id), title)


def test_list_workspaces(repo):
    assert [w.name for w in ListWorkspaces(repo)()] == ["doc", "notes"]


def test_open_page_returns_its_content(repo):
    view = OpenPage(repo)("doc", PageId.parse("accueil"))

    assert view.page.title == "Accueil"
    assert len(view.page.blocks) == 1


def test_breadcrumb_goes_from_main_page_to_current_page(repo):
    view = OpenPage(repo)("doc", PageId.parse("accueil/architecture/api"))

    assert view.breadcrumb == (
        summary("accueil", "Accueil"),
        summary("accueil/architecture", "Architecture"),
        summary("accueil/architecture/api", "API"),
    )


def test_open_page_lists_its_children(repo):
    view = OpenPage(repo)("doc", PageId.parse("accueil"))

    assert view.children == (
        summary("accueil/architecture", "Architecture"),
        summary("accueil/glossaire", "Glossaire"),
    )


def test_open_unknown_page(repo):
    with pytest.raises(PageNotFound):
        OpenPage(repo)("doc", PageId.parse("accueil/inconnue"))

"""L'arborescence de la barre latérale : seulement les pages qui ont des sous-pages, une branche à la fois."""

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.ports import PageNotFound
from wiki.application.use_cases import GetBranch
from wiki.domain.model import PageId, PageLink, Paragraph, Span


@pytest.fixture
def repo() -> InMemoryWorkspaceRepository:
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("doc", "accueil/architecture", "Architecture")
    repo.add_page("doc", "accueil/architecture/api", "API")
    repo.add_page("doc", "accueil/architecture/api/routes", "Routes")
    repo.add_page("doc", "accueil/architecture/stockage", "Stockage")
    repo.add_page("doc", "accueil/guide", "Guide")
    repo.add_page("doc", "accueil/guide/premiers-pas", "Premiers pas")
    repo.add_page("doc", "accueil/glossaire", "Glossaire")
    # L'accueil lie le guide avant l'architecture : c'est l'ordre de ses sous-pages.
    link = lambda text, target: Paragraph((Span(text, link=PageLink(PageId.parse(target))),))  # noqa: E731
    repo.set_blocks("doc", "accueil", (link("Guide", "accueil/guide"), link("Architecture", "accueil/architecture")))
    return repo


def test_a_branch_shows_only_the_sub_pages_that_have_sub_pages_in_the_order_of_the_page(repo):
    branch = GetBranch(repo)("doc", PageId.parse("accueil"))

    assert branch.page.title == "Accueil"
    assert [(b.page.title, b.has_branches) for b in branch.children] == [("Guide", False), ("Architecture", True)]


def test_a_deeper_branch(repo):
    branch = GetBranch(repo)("doc", PageId.parse("accueil/architecture"))

    assert [(b.page.title, b.has_branches) for b in branch.children] == [("API", False)]


def test_an_unknown_page_has_no_branch(repo):
    with pytest.raises(PageNotFound):
        GetBranch(repo)("doc", PageId.parse("accueil/inconnue"))

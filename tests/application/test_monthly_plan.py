"""Planning mensuel : une page « AAAA-MM. Task » créée sous une page, avec son lien à l'endroit choisi."""

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.planning import CreateMonthlyPlan
from wiki.application.ports import AlreadyExists, VersionConflict
from wiki.application.reading import OpenPage
from wiki.domain.model import PageId
from wiki.domain.planning import InvalidMonth

ACCUEIL = PageId.parse("accueil")
PLAN = PageId.parse("accueil/2026-11-task")


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.set_chunks("doc", "accueil", ("Intro.",))
    return repo


def version(repo):
    return OpenPage(repo)("doc", ACCUEIL).page.version


def test_the_plan_is_created_under_the_page_with_its_link_there(repo):
    summary = CreateMonthlyPlan(repo)("doc", ACCUEIL, "2026-11", 1, version(repo))

    assert summary.id == PLAN and summary.title == "2026-11. Task"
    assert "## Month" in repo.read_source("doc", PLAN).markdown
    assert "2026-11. Task" in repo.read_source("doc", ACCUEIL).markdown


def test_an_existing_plan_of_the_month_is_not_overwritten(repo):
    create = CreateMonthlyPlan(repo)
    create("doc", ACCUEIL, "2026-11", 1, version(repo))

    with pytest.raises(AlreadyExists):
        create("doc", ACCUEIL, "2026-11", 1, version(repo))


def test_a_wrong_month_creates_nothing(repo):
    with pytest.raises(InvalidMonth):
        CreateMonthlyPlan(repo)("doc", ACCUEIL, "2026-13", 1, version(repo))


def test_a_stale_page_version_creates_nothing(repo):
    with pytest.raises(VersionConflict):
        CreateMonthlyPlan(repo)("doc", ACCUEIL, "2026-11", 1, "périmée")

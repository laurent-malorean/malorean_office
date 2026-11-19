"""Historique d'une page : la liste de ses versions, une ancienne version, la restaurer."""

from datetime import datetime, timezone

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.history import OpenVersion, PageHistory, RestoreVersion, VersionNotFound
from wiki.application.ports import VersionConflict
from wiki.application.use_cases import OpenPage
from wiki.application.ports import Version
from wiki.domain.model import PageId

ACCUEIL = PageId.parse("accueil")
V1 = Version("v1", datetime(2026, 10, 14, 9, 0, tzinfo=timezone.utc), "laurent", "Modifié : accueil")
V2 = Version("v2", datetime(2026, 10, 14, 10, 0, tzinfo=timezone.utc), "clé chatgpt", "Modifié : accueil")


class History:
    texts = {"v1": "---\ntitle: Accueil d'avant\nsource: x\n---\nAncien texte.\n"}

    def versions(self, workspace, page_id, limit=100):
        return [V2, V1] if page_id == ACCUEIL else []

    def page_at(self, workspace, page_id, version_id):
        if version_id not in self.texts:
            raise LookupError(version_id)
        return self.texts[version_id]


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    return repo


def test_the_versions_of_a_page_most_recent_first(repo):
    assert PageHistory(repo, History())("doc", ACCUEIL) == [V2, V1]


def test_the_versions_of_an_unknown_page_are_refused(repo):
    from wiki.application.ports import PageNotFound

    with pytest.raises(PageNotFound):
        PageHistory(repo, History())("doc", PageId.parse("accueil/absente"))


def test_an_old_version_is_opened_as_a_page(repo):
    page = OpenVersion(repo, History())("doc", ACCUEIL, "v1")

    assert page.title == "Accueil d'avant"
    assert "Ancien texte." in page.markdown


def test_an_unknown_version_is_refused(repo):
    with pytest.raises(VersionNotFound):
        OpenVersion(repo, History())("doc", ACCUEIL, "inconnue")


def test_restoring_rewrites_the_whole_file_as_a_new_version(repo):
    current = OpenPage(repo)("doc", ACCUEIL).page.version

    RestoreVersion(repo, History())("doc", ACCUEIL, "v1", current)

    assert repo.read_file("doc", ACCUEIL) == History.texts["v1"]


def test_restoring_on_an_outdated_page_is_refused(repo):
    with pytest.raises(VersionConflict):
        RestoreVersion(repo, History())("doc", ACCUEIL, "v1", "perimee")

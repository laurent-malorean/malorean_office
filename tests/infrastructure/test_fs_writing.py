from pathlib import Path

import pytest

from wiki.application.ports import PageNotFound, VersionConflict
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ACCUEIL = PageId.parse("accueil")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc").mkdir()
    (tmp_path / "doc/accueil.md").write_text("---\ntitle: Accueil\ntags: [a]\n---\nBonjour.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def repo(root: Path) -> FileSystemWorkspaceRepository:
    return FileSystemWorkspaceRepository(root)


def test_source_is_the_markdown_without_its_header(repo):
    source = repo.read_source("doc", ACCUEIL)

    assert source.markdown == "Bonjour.\n"
    assert source.version


def test_page_carries_the_same_version_as_its_source(repo):
    assert repo.get_page("doc", ACCUEIL).version == repo.read_source("doc", ACCUEIL).version


def test_writing_replaces_the_body_and_keeps_the_header(root, repo):
    version = repo.read_source("doc", ACCUEIL).version

    saved = repo.write_source("doc", ACCUEIL, "Nouveau **texte**.", version)

    assert (root / "doc/accueil.md").read_text(encoding="utf-8") == "---\ntitle: Accueil\ntags: [a]\n---\nNouveau **texte**.\n"
    assert saved.markdown == "Nouveau **texte**.\n"
    assert saved.version != version


def test_writing_a_file_without_header(root, repo):
    (root / "doc/accueil.md").write_text("Sans en-tête.", encoding="utf-8")
    version = repo.read_source("doc", ACCUEIL).version

    repo.write_source("doc", ACCUEIL, "Modifié.", version)

    assert (root / "doc/accueil.md").read_text(encoding="utf-8") == "Modifié.\n"


def test_writing_with_an_outdated_version_is_refused(repo):
    old = repo.read_source("doc", ACCUEIL).version
    repo.write_source("doc", ACCUEIL, "Premier.", old)

    with pytest.raises(VersionConflict):
        repo.write_source("doc", ACCUEIL, "Second.", old)


def test_a_change_made_outside_the_wiki_is_detected(root, repo):
    version = repo.read_source("doc", ACCUEIL).version
    (root / "doc/accueil.md").write_text("Modifié à la main.", encoding="utf-8")

    with pytest.raises(VersionConflict):
        repo.write_source("doc", ACCUEIL, "Écrasement.", version)
    assert (root / "doc/accueil.md").read_text(encoding="utf-8") == "Modifié à la main."


def test_writing_an_unknown_page(repo):
    with pytest.raises(PageNotFound):
        repo.write_source("doc", PageId.parse("accueil/absente"), "x", "v")

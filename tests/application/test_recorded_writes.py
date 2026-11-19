"""Chaque écriture faite par le wiki le signale (workspace, page, auteur) : l'historique ne dépend pas du surveillant
de fichiers pour savoir ce que le wiki a écrit, ni qui l'a écrit."""

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.history import RecordedWrites, current_author
from wiki.domain.model import PageId

ACCUEIL = PageId.parse("accueil")


def test_each_write_is_reported_with_its_page_and_author():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    reported = []
    recorded = RecordedWrites(repo, lambda workspace, page, author: reported.append((workspace, page, author)))
    token = current_author.set("laurent")
    try:
        version = recorded.get_page("doc", ACCUEIL).version
        recorded.write_source("doc", ACCUEIL, "Nouveau.", version)
        recorded.create_page("doc", PageId.parse("accueil/a"), "A")
        recorded.trash_page("doc", PageId.parse("accueil/a"))
    finally:
        current_author.reset(token)

    assert reported == [("doc", ACCUEIL, "laurent"), ("doc", PageId.parse("accueil/a"), "laurent"), ("doc", None, "laurent")]


def test_reading_reports_nothing_and_a_refused_write_neither():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    reported = []
    recorded = RecordedWrites(repo, lambda *change: reported.append(change))

    recorded.get_page("doc", ACCUEIL)
    recorded.page_titles("doc")
    try:
        recorded.write_source("doc", ACCUEIL, "x", "version périmée")
    except Exception:
        pass

    assert reported == []

"""Kanban : créer un tableau sous une page (trois colonnes), l'ouvrir, l'enregistrer ; il n'a pas de sous-pages."""

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.kanbans import CreateBoard, OpenBoard, SaveBoard
from wiki.application.ports import VersionConflict
from wiki.application.reading import OpenPage
from wiki.application.writing import CreateChildPage
from wiki.domain.kanban import Board, Card, Column, NotABoard, new_board
from wiki.domain.model import PageHasNoSubPages, PageId, Property

ACCUEIL = PageId.parse("accueil")
TABLEAU = PageId.parse("accueil/projet-demo")


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.set_chunks("doc", "accueil", ("Intro.",))
    return repo


def version(repo, page=ACCUEIL):
    return OpenPage(repo)("doc", page).page.version


def create(repo):
    return CreateBoard(repo)("doc", ACCUEIL, "Projet démo", 1, version(repo))


def test_a_board_is_created_under_a_page_with_three_columns(repo):
    summary = create(repo)

    assert summary.id == TABLEAU
    assert Property("type", "kanban") in OpenPage(repo)("doc", TABLEAU).page.properties
    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources[1] == "[Projet démo](accueil/projet-demo)"
    assert OpenBoard(repo)("doc", TABLEAU).board == new_board()


def test_a_board_is_born_with_its_columns_in_a_single_write(repo):
    """Le wiki arrêté juste après la création : jamais de tableau vide."""

    class StopsAfterCreating(type(repo)):
        def write_typed(self, *args, **kwargs):
            raise SystemExit("arrêt du wiki")

    repo.__class__ = StopsAfterCreating
    create(repo)

    assert OpenBoard(repo)("doc", TABLEAU).board == new_board()


def test_a_board_is_saved_then_opened_again(repo):
    create(repo)
    board = Board((Column("À faire", (Card("Préparer la démo"),)),))

    new_version = SaveBoard(repo)("doc", TABLEAU, board, OpenBoard(repo)("doc", TABLEAU).version)

    opened = OpenBoard(repo)("doc", TABLEAU)
    assert opened.board == board and opened.version == new_version and opened.page.title == "Projet démo"


def test_a_board_changed_meanwhile_is_not_overwritten(repo):
    create(repo)

    with pytest.raises(VersionConflict):
        SaveBoard(repo)("doc", TABLEAU, Board(()), "perimee")


def test_an_ordinary_page_is_not_a_board(repo):
    with pytest.raises(NotABoard):
        OpenBoard(repo)("doc", ACCUEIL)


def test_a_board_has_no_sub_pages(repo):
    create(repo)

    with pytest.raises(PageHasNoSubPages):
        CreateChildPage(repo)("doc", TABLEAU, "Sous-page", 0, version(repo, TABLEAU))

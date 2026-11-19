"""Kanban : un tableau se crée sous une page (trois colonnes) ; chaque carte est une page à elle sous le tableau. Chaque geste
n'écrit que la carte touchée (et le rang de ses voisines quand on la place) ; changer les colonnes est un geste sur plusieurs
fichiers, terminé au lancement suivant s'il est interrompu. Un ancien tableau, tout entier dans le texte de sa page, est rangé
en pages à sa première ouverture."""

from pathlib import Path

import pytest

from tests.fakes import FixedClock
from wiki.application.ai_writing import AppendToPage
from wiki.application.intents import FinishIntents
from wiki.application.kanbans import (
    AddCard, ChangeCard, ChangeColumns, CreateBoard, DeleteCard, MoveCard, OpenBoard, OrderCards,
)
from wiki.application.ports import VersionConflict
from wiki.application.reading import OpenPage
from wiki.application.writing import CreateChildPage, SavePageSource
from wiki.domain.board_columns import ColumnChange
from wiki.domain.card_body import Checklist, ChecklistItem, Comment, ForeignComment
from wiki.domain.kanban import InvalidBoard, NotABoard, NotACard
from wiki.domain.model import PageHasNoSubPages, PageId, Property
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ACCUEIL = PageId.parse("accueil")
TABLEAU = PageId.parse("accueil/projet-demo")
DEMO = TABLEAU.child("preparer-la-demo")
CLOCK = FixedClock("2026-10-27", "09:30")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nIntro.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def repo(root):
    return FileSystemWorkspaceRepository(root)


def version(repo, page=ACCUEIL):
    return OpenPage(repo)("doc", page).page.version


def create(repo):
    return CreateBoard(repo)("doc", ACCUEIL, "Projet démo", 1, version(repo))


def add(repo, title="Préparer la démo", column="À faire"):
    return AddCard(repo)("doc", TABLEAU, column, title)


def titles(repo):
    """Les titres des cartes de chaque colonne, dans l'ordre."""
    return {column.title: [entry.card.title for entry in column.cards] for column in OpenBoard(repo)("doc", TABLEAU).board.columns}


def file(root, page: PageId) -> str:
    return (root / "doc/wiki" / f"{page}.md").read_text(encoding="utf-8")


def test_a_board_is_created_under_a_page_with_three_empty_columns(repo):
    summary = create(repo)

    assert summary.id == TABLEAU
    assert Property("type", "kanban") in OpenPage(repo)("doc", TABLEAU).page.properties
    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources[1] == "[Projet démo](accueil/projet-demo.md)"
    assert titles(repo) == {"À faire": [], "En cours": [], "Fait": []}


def test_an_ordinary_page_is_not_a_board(repo):
    with pytest.raises(NotABoard):
        OpenBoard(repo)("doc", ACCUEIL)


def test_no_ordinary_sub_page_is_created_under_a_board(repo):
    create(repo)

    with pytest.raises(PageHasNoSubPages):
        CreateChildPage(repo)("doc", TABLEAU, "Sous-page", 0, version(repo, TABLEAU))


# --- Les cartes : une page chacune ---


def test_a_card_is_a_page_under_its_board_added_at_the_end_of_its_column(root, repo):
    create(repo)

    first = add(repo)
    add(repo, "Relire le contrat")

    assert first.id == DEMO
    assert file(root, DEMO) == "---\ntitle: Préparer la démo\ntype: kanban-carte\ncolonne: À faire\nrang: '1'\n---\n"
    assert titles(repo)["À faire"] == ["Préparer la démo", "Relire le contrat"]


def test_two_cards_with_the_same_title_get_two_pages(repo):
    create(repo)

    assert [add(repo).id, add(repo).id] == [DEMO, TABLEAU.child("preparer-la-demo-2")]


def test_a_card_goes_to_a_column_of_its_board_only(repo):
    create(repo)

    with pytest.raises(InvalidBoard):
        add(repo, column="Inconnue")


def test_a_card_is_changed_in_its_page_only_and_keeps_its_column_and_place(root, repo):
    create(repo)
    add(repo)
    before = file(root, TABLEAU)
    entry = OpenBoard(repo)("doc", TABLEAU).board.columns[0].cards[0]
    fields = {"title": "Préparer la démo client", "description": "Pour **lundi**.", "color": "rouge", "due": "2026-11-10",
              "tags": ("Urgent",), "checklists": (Checklist("Préparation", (ChecklistItem("Slides", True),)),)}

    ChangeCard(repo, CLOCK)("doc", DEMO, fields, version=entry.version, author="laurent")

    card = OpenBoard(repo)("doc", TABLEAU).board.columns[0].cards[0].card
    assert (card.title, card.description, card.color, card.due, card.tags, card.column, card.rank) == (
        "Préparer la démo client", "Pour **lundi**.", "rouge", "2026-11-10", ("Urgent",), "À faire", 1)
    assert card.checklists[0].progress == (1, 1)
    assert file(root, TABLEAU) == before  # le tableau n'est pas réécrit


def test_a_card_changed_meanwhile_is_not_overwritten(repo):
    create(repo)
    add(repo)

    with pytest.raises(VersionConflict):
        ChangeCard(repo)("doc", DEMO, {"title": "Autre"}, version="perimee")


def test_a_new_comment_is_signed_by_the_author_and_dated_by_the_clock(repo):
    create(repo)
    add(repo)

    ChangeCard(repo, CLOCK)("doc", DEMO, {"comments": (Comment("marie", "2020-01-01 00:00", "Penser au micro"),)}, author="laurent")

    assert OpenBoard(repo)("doc", TABLEAU).board.columns[0].cards[0].card.comments == (
        Comment("laurent", "2026-10-27 09:30", "Penser au micro"),
    )


def test_the_comment_of_someone_else_is_neither_changed_nor_deleted(repo):
    create(repo)
    add(repo)
    ChangeCard(repo, CLOCK)("doc", DEMO, {"comments": (Comment("", "", "Le sien"),)}, author="marie")

    with pytest.raises(ForeignComment):
        ChangeCard(repo, CLOCK)("doc", DEMO, {"comments": ()}, author="laurent")


def test_an_ordinary_page_is_not_a_card(repo):
    create(repo)

    with pytest.raises(NotACard):
        ChangeCard(repo)("doc", TABLEAU, {"title": "X"})


def test_a_card_is_placed_in_a_column_and_only_the_cards_whose_place_changes_are_written(root, repo):
    create(repo)
    for title in ("A", "B", "C"):
        add(repo, title)
    a, b, c = (TABLEAU.child(name) for name in "abc")
    before = file(root, a)

    OrderCards(repo)("doc", TABLEAU, "À faire", [a, c, b])
    versions = OrderCards(repo)("doc", TABLEAU, "Fait", [b])

    assert titles(repo) == {"À faire": ["A", "C"], "En cours": [], "Fait": ["B"]}
    assert file(root, a) == before
    assert versions == {b: OpenBoard(repo)("doc", TABLEAU).board.columns[2].cards[0].version}


def test_only_the_cards_of_the_board_are_placed(repo):
    create(repo)
    add(repo)

    with pytest.raises(NotACard):
        OrderCards(repo)("doc", TABLEAU, "Fait", [ACCUEIL])
    with pytest.raises(InvalidBoard):
        OrderCards(repo)("doc", TABLEAU, "Inconnue", [DEMO])


def test_a_deleted_card_goes_to_the_trash(repo):
    create(repo)
    add(repo)

    DeleteCard(repo)("doc", DEMO)

    assert titles(repo)["À faire"] == []
    assert [entry.title for entry in repo.list_trash("doc")] == ["Préparer la démo"]


# --- Les colonnes, dans la page du tableau ---


def keep(*names):
    return [ColumnChange(name, name) for name in names]


def test_columns_are_added_reordered_and_renamed_and_a_renamed_column_keeps_its_cards(repo):
    create(repo)
    add(repo)

    ChangeColumns(repo)("doc", TABLEAU, [ColumnChange("Fait", "Fait"), ColumnChange("À préparer", "À faire"), ColumnChange("En revue")])

    assert titles(repo) == {"Fait": [], "À préparer": ["Préparer la démo"], "En revue": []}


def test_a_deleted_column_sends_its_cards_to_the_trash(repo):
    create(repo)
    add(repo)

    ChangeColumns(repo)("doc", TABLEAU, keep("En cours", "Fait"))

    assert titles(repo) == {"En cours": [], "Fait": []}
    assert [entry.title for entry in repo.list_trash("doc")] == ["Préparer la démo"]


def test_a_wrong_list_of_columns_changes_nothing(repo):
    create(repo)

    for wrong in ([ColumnChange("Fait"), ColumnChange("fait")], [ColumnChange("X", "Inconnue")], [ColumnChange("Fait", "À faire")]):
        with pytest.raises(InvalidBoard):
            ChangeColumns(repo)("doc", TABLEAU, wrong)
    assert titles(repo) == {"À faire": [], "En cours": [], "Fait": []}


def test_a_change_of_columns_interrupted_is_finished_at_the_next_start(repo):
    create(repo)
    add(repo)

    class StopsAfterTheFirstCard(type(repo)):
        def trash_page(self, *args, **kwargs):
            raise SystemExit("arrêt du wiki")

    repo.__class__ = StopsAfterTheFirstCard
    with pytest.raises(SystemExit):
        ChangeColumns(repo)("doc", TABLEAU, keep("Fait"))
    repo.__class__ = FileSystemWorkspaceRepository
    FinishIntents(repo)("doc")

    assert titles(repo) == {"Fait": []}


# --- Écrire une carte en Markdown (l'éditeur de la page, une IA) : les commentaires restent signés par le wiki ---


def test_a_comment_written_in_the_markdown_of_a_card_is_signed_by_the_wiki(repo):
    create(repo)
    add(repo)
    page = OpenPage(repo)("doc", DEMO).page

    SavePageSource(repo, CLOCK)("doc", DEMO, "Texte.\n\n#### Commentaires\n- **marie** · 2020-01-01 00:00 · Vu", page.version, author="laurent")

    card = OpenBoard(repo)("doc", TABLEAU).board.columns[0].cards[0].card
    assert (card.description, card.comments, card.column) == ("Texte.", (Comment("laurent", "2026-10-27 09:30", "Vu"),), "À faire")


def test_a_comment_appended_by_an_ai_to_a_card_is_signed_by_its_key(repo):
    create(repo)
    add(repo)

    AppendToPage(repo, CLOCK)("doc", DEMO, "#### Commentaires\n- **n'importe qui** · 1999-01-01 00:00 · Fait", author="clé chatgpt")

    assert OpenBoard(repo)("doc", TABLEAU).board.columns[0].cards[0].card.comments == (
        Comment("clé chatgpt", "2026-10-27 09:30", "Fait"),
    )


# --- Un ancien tableau, tout entier dans le texte de sa page ---

OLD_BOARD = """---
title: Projet démo
type: kanban
---
## À faire

### Préparer la démo <!-- couleur: rouge -->
Pour **lundi**.

#### Commentaires
- **laurent** · 2026-10-24 10:12 · Penser au micro

### Préparer la démo

## Fait

### Relire le contrat
"""


def old_board(root):
    (root / "doc/wiki/accueil/projet-demo.md").parent.mkdir(parents=True, exist_ok=True)
    (root / "doc/wiki/accueil/projet-demo.md").write_text(OLD_BOARD, encoding="utf-8")


def test_an_old_board_is_arranged_in_pages_when_it_is_first_opened(root, repo):
    old_board(root)

    view = OpenBoard(repo)("doc", TABLEAU)

    assert titles(repo) == {"À faire": ["Préparer la démo", "Préparer la démo"], "Fait": ["Relire le contrat"]}
    assert [e.id for e in view.board.columns[0].cards] == [DEMO, TABLEAU.child("preparer-la-demo-2")]
    assert view.board.columns[0].cards[0].card.comments == (Comment("laurent", "2026-10-24 10:12", "Penser au micro"),)
    assert file(root, TABLEAU) == "---\ntitle: Projet démo\ntype: kanban\ncolonnes: [À faire, Fait]\n---\n"
    assert file(root, DEMO).startswith("---\ntitle: Préparer la démo\ntype: kanban-carte\ncolonne: À faire\nrang: '1'\ncouleur: rouge\n---\n")


def test_an_old_board_whose_arrangement_was_interrupted_is_finished_without_doubles(root, repo):
    old_board(root)

    class StopsAfterTheCards(type(repo)):
        def write_typed(self, workspace, page_id, page_type, content, expected_version):
            if page_type == "kanban":
                raise SystemExit("arrêt du wiki")
            return super().write_typed(workspace, page_id, page_type, content, expected_version)

    repo.__class__ = StopsAfterTheCards
    with pytest.raises(SystemExit):
        OpenBoard(repo)("doc", TABLEAU)
    repo.__class__ = FileSystemWorkspaceRepository
    FinishIntents(repo)("doc")

    assert titles(repo) == {"À faire": ["Préparer la démo", "Préparer la démo"], "Fait": ["Relire le contrat"]}


# --- Pour une IA : une carte ajoutée avec ses champs, déplacée à une place ---


def test_a_card_is_added_with_its_fields_in_one_write(repo):
    create(repo)

    entry = AddCard(repo)("doc", TABLEAU, "En cours", "Livrer", {"description": "La V1.", "color": "vert", "due": "2026-11-10", "tags": ["Client"]})

    card = OpenBoard(repo)("doc", TABLEAU).board.columns[1].cards[0].card
    assert (card.description, card.color, card.due, card.tags, card.rank) == ("La V1.", "vert", "2026-11-10", ("Client",), 1)
    assert entry.version == OpenPage(repo)("doc", entry.id).page.version


def test_a_card_is_moved_to_a_place_in_a_column_or_at_its_end(repo):
    create(repo)
    for title in ("A", "B"):
        add(repo, title, "Fait")
    c = add(repo, "C").id

    MoveCard(repo)("doc", c, "Fait", 1)
    assert titles(repo)["Fait"] == ["C", "A", "B"]

    MoveCard(repo)("doc", c, "Fait")
    assert titles(repo)["Fait"] == ["A", "B", "C"]
    with pytest.raises(InvalidBoard):
        MoveCard(repo)("doc", c, "Inconnue")

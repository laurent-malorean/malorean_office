"""Kanban : un type de page du wiki, comme Trello. Des colonnes de cartes ; une carte a une description, des
checklists (une ou plusieurs), des commentaires et une couleur."""

import pytest

from wiki.domain.kanban import Board, Card, Checklist, ChecklistItem, Column, Comment, InvalidBoard, is_kanban, new_board
from wiki.domain.model import Page, PageId, Property


def test_a_page_is_a_kanban_by_its_type_property():
    page = Page(PageId.parse("accueil/tableau"), "Tableau", ())

    assert is_kanban(Page(page.id, page.title, (), properties=(Property("type", "kanban"),)))
    assert not is_kanban(page)


def test_a_new_board_has_three_columns():
    assert [c.title for c in new_board().columns] == ["À faire", "En cours", "Fait"]


def test_titles_are_one_trimmed_line_and_cannot_be_empty():
    assert Card("  Préparer\nla démo ").title == "Préparer la démo"
    assert Column(" À faire ").title == "À faire"
    for make in (lambda: Card(" "), lambda: Column(""), lambda: Checklist(" "), lambda: ChecklistItem("")):
        with pytest.raises(InvalidBoard):
            make()


def test_a_card_has_a_description_checklists_comments_and_a_color():
    card = Card(
        "Préparer la démo",
        description="Pour **lundi**.\n\n",
        checklists=(Checklist("Préparation", (ChecklistItem("Slides", done=True), ChecklistItem("Répétition"))),),
        comments=(Comment("laurent", "2026-10-24 10:12", "Penser au micro"),),
        color="rouge",
    )

    assert card.description == "Pour **lundi**."
    assert card.checklists[0].progress == (1, 2)
    with pytest.raises(InvalidBoard):
        Card("X", color="fuchsia")


def test_a_comment_needs_a_text():
    with pytest.raises(InvalidBoard):
        Comment("laurent", "2026-10-24 10:12", "  ")


def test_a_board_holds_its_columns_in_order():
    board = Board((Column("À faire", (Card("A"), Card("B"))), Column("Fait")))

    assert [card.title for card in board.columns[0].cards] == ["A", "B"]

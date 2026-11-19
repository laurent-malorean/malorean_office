"""Kanban : un type de page du wiki, comme Trello. Des colonnes (dans la page du tableau) et des cartes, chacune une page à elle :
une description, des checklists, des commentaires, une couleur, une échéance, des tags, sa colonne et son rang."""

import pytest

from wiki.domain.card_body import Checklist, ChecklistItem, Comment
from wiki.domain.kanban import (
    Board, Card, Column, InvalidBoard, board_of, card_from, card_of, card_properties, changed_card, check_columns, is_card,
    is_kanban,
)
from wiki.domain.model import Page, PageId, Property


def test_a_page_is_a_kanban_or_a_card_by_its_type_property():
    page = Page(PageId.parse("accueil/tableau"), "Tableau", ())

    assert is_kanban(Page(page.id, page.title, (), properties=(Property("type", "kanban"),)))
    assert is_card(Page(page.id, page.title, (), properties=(Property("type", "kanban-carte"),)))
    assert not is_kanban(page) and not is_card(page)


def test_titles_are_one_trimmed_line_and_cannot_be_empty():
    assert Card("  Préparer\nla démo ").title == "Préparer la démo"
    assert Column(" À faire ").title == "À faire"
    for make in (lambda: Card(" "), lambda: Column("")):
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


def test_a_board_holds_its_columns_in_order():
    board = Board((Column("À faire", (Card("A"), Card("B"))), Column("Fait")))

    assert [card.title for card in board.columns[0].cards] == ["A", "B"]


# --- Les colonnes, dans la page du tableau ---


def test_the_columns_of_a_board_are_trimmed_lines_without_duplicates():
    assert check_columns([" À faire ", "En  cours"]) == ("À faire", "En cours")
    for bad in (["À faire", "à faire"], [""], ["Deux\nlignes"]):
        with pytest.raises(InvalidBoard):
            check_columns(bad)


def test_a_board_puts_each_card_in_its_column_by_rank_then_in_the_given_order():
    cards = [Card("C", column="À faire"), Card("B", column="À faire", rank=2), Card("A", column="À faire", rank=1),
             Card("D", column="Fait", rank=1), Card("E", column="À faire")]

    board = board_of(("À faire", "Fait"), cards)

    assert [[c.title for c in column.cards] for column in board.columns] == [["A", "B", "C", "E"], ["D"]]
    assert [column.title for column in board.columns] == ["À faire", "Fait"]


def test_a_card_whose_column_is_gone_goes_to_the_first_one():
    board = board_of(("À faire", "Fait"), [Card("Perdue", column="Supprimée")])

    assert [c.title for c in board.columns[0].cards] == ["Perdue"]


def test_a_board_can_hold_entries_that_carry_a_card():
    entries = [("b", Card("B", column="Fait")), ("a", Card("A", column="À faire"))]

    board = board_of(("À faire", "Fait"), entries, card_of=lambda entry: entry[1])

    assert [[e[0] for e in column.cards] for column in board.columns] == [["a"], ["b"]]


# --- La page d'une carte : ses champs en propriétés, son corps en texte ---


def test_a_card_page_has_its_column_and_rank_and_only_the_fields_it_has():
    assert card_properties(Card("Livrer", column="En cours", rank=2)) == {"type": "kanban-carte", "colonne": "En cours", "rang": "2"}
    assert card_properties(Card("Livrer", color="rouge", due="2026-11-10", tags=("Urgent", "Site mobile"), column="Fait")) == {
        "type": "kanban-carte", "colonne": "Fait", "couleur": "rouge", "echeance": "2026-11-10", "tags": "Urgent, Site mobile",
    }


def test_a_card_is_read_back_from_its_page():
    card = Card("Livrer", "Pour **lundi**.", (Checklist("Préparation", (ChecklistItem("Slides", True),)),),
                (Comment("laurent", "2026-10-24 10:12", "Penser au micro"),), "rouge", "2026-11-10", ("Urgent",), "En cours", 3)
    page = Page(PageId.parse("accueil/tableau/livrer"), "Livrer", (),
                properties=tuple(Property(name, value) for name, value in card_properties(card).items()),
                markdown="Pour **lundi**.\n\n#### Checklist : Préparation\n- [x] Slides\n\n#### Commentaires\n- **laurent** · 2026-10-24 10:12 · Penser au micro")

    assert card_of(page) == card


def test_a_color_or_a_due_day_written_by_hand_out_of_the_rules_is_ignored():
    card = card_from({"colonne": "À faire", "couleur": "fuchsia", "echeance": "demain", "rang": "deux"}, "Livrer", "")

    assert (card.color, card.due, card.rank) == ("", "", None)


def test_a_card_changed_in_its_window_keeps_its_column_and_rank():
    before = Card("Livrer", column="En cours", rank=2)

    assert changed_card(before, Card("Livrer vite", color="rouge")) == Card("Livrer vite", color="rouge", column="En cours", rank=2)


def test_a_card_may_have_a_due_day_which_must_be_a_real_day():
    assert Card("Livrer", due="2026-11-10").due == "2026-11-10"
    assert Card("Livrer").due == ""
    for bad in ("demain", "2026-13-01", "2026-02-30", "10/11/2026"):
        with pytest.raises(InvalidBoard):
            Card("Livrer", due=bad)


def test_a_card_has_tags_one_line_each_without_duplicates():
    card = Card("Livrer", tags=(" Urgent ", "site  mobile", "URGENT", "", "Site mobile"))

    assert card.tags == ("Urgent", "site mobile")
    assert Card("Livrer").tags == ()
    for bad in ("a,b", "a<b", "a>b"):
        with pytest.raises(InvalidBoard):
            Card("Livrer", tags=(bad,))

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


# --- Commentaires signés par le wiki : l'auteur et la date ne viennent pas de qui enregistre ---

from wiki.domain.kanban import ForeignComment, sign_comments  # noqa: E402

NOW = "2026-10-25 09:00"


def board_with(*cards: Card, column: str = "À faire") -> Board:
    return Board((Column(column, cards),))


def card(title: str, *comments: Comment) -> Card:
    return Card(title, comments=comments)


def test_a_new_comment_gets_the_author_and_the_date_of_the_wiki():
    before = board_with(card("Démo"))
    after = board_with(card("Démo", Comment("marie", "2020-01-01 00:00", "Je signe pour Marie")))

    signed = sign_comments(before, after, "laurent", NOW)

    assert signed.columns[0].cards[0].comments == (Comment("laurent", NOW, "Je signe pour Marie"),)


def test_the_comments_already_there_are_kept_as_they_are_even_on_a_moved_card():
    marie = Comment("marie", "2026-10-24 10:12", "Penser au micro")
    before = Board((Column("À faire", (card("Démo", marie),)), Column("Fait", ())))
    after = Board((Column("À faire", ()), Column("Fait", (card("Démo", marie),))))

    assert sign_comments(before, after, "laurent", NOW) == after


def test_the_author_edits_their_own_comment_which_keeps_its_date():
    before = board_with(card("Démo", Comment("laurent", "2026-10-24 10:12", "Penser au micro")))
    after = board_with(card("Démo", Comment("laurent", "2026-10-24 10:12", "Penser au micro et au câble")))

    assert sign_comments(before, after, "laurent", NOW) == after


def test_the_comment_of_someone_else_cannot_be_changed():
    before = board_with(card("Démo", Comment("marie", "2026-10-24 10:12", "Penser au micro")))
    after = board_with(card("Démo", Comment("marie", "2026-10-24 10:12", "Rien à prévoir")))

    with pytest.raises(ForeignComment):
        sign_comments(before, after, "laurent", NOW)


def test_the_comment_of_someone_else_cannot_be_deleted():
    before = board_with(card("Démo", Comment("marie", "2026-10-24 10:12", "Penser au micro")))
    after = board_with(card("Démo"))

    with pytest.raises(ForeignComment):
        sign_comments(before, after, "laurent", NOW)


def test_deleting_a_card_deletes_its_comments_whoever_wrote_them():
    before = board_with(card("Démo", Comment("marie", "2026-10-24 10:12", "Penser au micro")), card("Contrat"))
    after = board_with(card("Contrat"))

    assert sign_comments(before, after, "laurent", NOW) == after


def test_the_author_deletes_their_own_comment():
    before = board_with(card("Démo", Comment("laurent", "2026-10-24 10:12", "Penser au micro")))
    after = board_with(card("Démo"))

    assert sign_comments(before, after, "laurent", NOW) == after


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


# --- La signature d'un commentaire, commune aux cartes de Kanban et aux actions du CRM ---

from wiki.domain.kanban import forbid_foreign_removals, sign_comment  # noqa: E402


def test_one_comment_is_signed_against_the_stored_ones_which_are_used_up():
    mine, others = Comment("laurent", "2026-10-24 10:00", "A moi"), Comment("clé chatgpt", "2026-10-24 11:00", "A l'autre")
    stored = [(mine, "carte"), (others, "carte")]

    assert sign_comment(stored, mine, "laurent", NOW) == mine  # inchangé : gardé tel quel
    assert sign_comment(stored, Comment("n'importe qui", "1999-01-01 00:00", "Neuf"), "laurent", NOW) == Comment("laurent", NOW, "Neuf")
    assert stored == [(others, "carte")]  # le commentaire gardé est retiré de ceux qu'il reste à retrouver
    with pytest.raises(ForeignComment):
        sign_comment(stored, Comment("clé chatgpt", others.date, "Modifié"), "laurent", NOW)


def test_a_comment_of_someone_else_may_not_disappear_unless_its_owner_does():
    others = Comment("clé chatgpt", "2026-10-24 11:00", "A l'autre")

    with pytest.raises(ForeignComment):
        forbid_foreign_removals([(others, "carte")], "laurent")
    forbid_foreign_removals([(others, "carte")], "laurent", still_there=lambda owner: owner != "carte")  # la carte a disparu avec lui
    forbid_foreign_removals([(Comment("laurent", "2026-10-24 10:00", "Le mien"), "carte")], "laurent")  # les siens se suppriment

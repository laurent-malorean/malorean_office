"""Le corps d'une carte : ce qu'une carte de Kanban et une action du CRM écrivent pareil dans leur page (description,
checklists, commentaires ; tags et rang en propriétés)."""

import pytest

from wiki.domain.card_body import (
    Checklist,
    ChecklistItem,
    Comment,
    ForeignComment,
    InvalidCard,
    card_body,
    forbid_foreign_removals,
    rank_from,
    rank_value,
    sign_comment,
    sign_page_comments,
    split_card_body,
    tags_from,
    tags_value,
)


def test_a_body_is_the_description_then_the_checklists_then_the_comments():
    checklist = Checklist("Préparation", (ChecklistItem("Slides", done=True), ChecklistItem("Répétition")))
    comment = Comment("laurent", "2026-10-24 10:12", "Penser au micro\net au câble")

    body = card_body("Pour **lundi**.", (checklist,), (comment,))

    assert body == (
        "Pour **lundi**.\n\n#### Checklist : Préparation\n- [x] Slides\n- [ ] Répétition\n\n"
        "#### Commentaires\n- **laurent** · 2026-10-24 10:12 · Penser au micro\n  et au câble"
    )
    assert split_card_body(body) == ("Pour **lundi**.", (checklist,), (comment,))


def test_an_empty_body_has_nothing():
    assert card_body("", (), ()) == ""
    assert split_card_body("") == ("", (), ())


def test_checklists_comments_and_items_need_a_text():
    for make in (lambda: Checklist(" "), lambda: ChecklistItem(""), lambda: Comment("laurent", "2026-10-24 10:12", "  ")):
        with pytest.raises(InvalidCard):
            make()


def test_tags_are_written_separated_by_commas_and_read_back():
    assert tags_value(("Urgent", "Site mobile")) == "Urgent, Site mobile"
    assert tags_from(" Urgent ,, Site mobile ") == ("Urgent", "Site mobile")
    assert tags_from("") == ()


def test_a_rank_is_a_number_or_nothing():
    assert rank_value(2) == "2"
    assert rank_value(None) == ""
    assert rank_from("3") == 3
    assert rank_from("") is None
    assert rank_from("trois") is None  # écrit à la main : pas de place choisie


# --- Les commentaires d'une carte ou d'une action : signés et datés par le wiki ---

NOW = "2026-11-02 14:30"
MINE = Comment("laurent", "2026-11-01 09:00", "Premier appel")
OTHERS = Comment("clé chatgpt", "2026-11-01 10:00", "Devis envoyé")


def test_a_new_comment_is_signed_and_dated_by_the_wiki_whatever_its_writer_says():
    signed = sign_page_comments((MINE,), (MINE, Comment("quelqu'un d'autre", "1999-01-01 00:00", "Relance")), "laurent", NOW)
    assert signed == (MINE, Comment("laurent", NOW, "Relance"))


def test_the_author_edits_and_deletes_their_own_comments_but_the_date_stays():
    assert sign_page_comments((MINE,), (Comment("laurent", MINE.date, "Premier appel, sans réponse"),), "laurent", NOW) == (
        Comment("laurent", MINE.date, "Premier appel, sans réponse"),
    )
    assert sign_page_comments((MINE, OTHERS), (OTHERS,), "laurent", NOW) == (OTHERS,)


def test_the_comment_of_someone_else_is_neither_edited_nor_deleted():
    with pytest.raises(ForeignComment):
        sign_page_comments((OTHERS,), (Comment("clé chatgpt", OTHERS.date, "Autre texte"),), "laurent", NOW)
    with pytest.raises(ForeignComment):
        sign_page_comments((OTHERS,), (), "laurent", NOW)


# --- La signature d'un commentaire, commune aux cartes de Kanban et aux actions du CRM ---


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

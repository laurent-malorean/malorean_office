"""Le corps d'une carte : ce qu'une action du CRM écrit dans sa page (description,
checklists, commentaires ; tags et rang en propriétés)."""

import pytest

from wiki.domain.card_body import (
    Checklist,
    ChecklistItem,
    Comment,
    InvalidCard,
    card_body,
    comments_markdown,
    rank_from,
    rank_value,
    split_card_body,
    tags_from,
)


def test_a_body_is_the_description_then_the_checklists_then_the_comments():
    checklist = Checklist("Préparation", (ChecklistItem("Slides", done=True), ChecklistItem("Répétition")))
    comment = Comment("2026-10-24 10:12", "Penser au micro\net au câble")

    body = card_body("Pour **lundi**.", (checklist,), (comment,))

    assert body == (
        "Pour **lundi**.\n\n#### Liste à cocher : Préparation\n- [x] Slides\n- [ ] Répétition\n\n"
        "#### Commentaires\n- 2026-10-24 10:12 · Penser au micro\n  et au câble"
    )
    assert split_card_body(body) == ("Pour **lundi**.", (checklist,), (comment,))


def test_an_empty_body_has_nothing():
    assert card_body("", (), ()) == ""
    assert split_card_body("") == ("", (), ())


def test_checklists_comments_and_items_need_a_text():
    for make in (lambda: Checklist(" "), lambda: ChecklistItem(""), lambda: Comment("2026-10-24 10:12", "  ")):
        with pytest.raises(InvalidCard):
            make()


def test_tags_are_read_from_a_list_or_from_a_text_separated_by_commas():
    assert tags_from(["Urgent", " Site mobile ", ""]) == ("Urgent", "Site mobile")
    assert tags_from(" Urgent ,, Site mobile ") == ("Urgent", "Site mobile")  # l'écriture d'avant : une chaîne à virgules
    assert tags_from("") == () and tags_from(None) == ()


def test_a_rank_is_a_number_or_nothing():
    assert rank_value(2) == "2"
    assert rank_value(None) == ""
    assert rank_from("3") == 3
    assert rank_from("") is None
    assert rank_from("trois") is None  # écrit à la main : pas de place choisie


# --- Les commentaires d'une action : datés, sans auteur ---


def test_a_comment_needs_a_date_at_the_format_of_the_file():
    with pytest.raises(InvalidCard):
        Comment("hier", "Relancé")


def test_a_comment_is_written_with_its_date_and_no_author():
    assert comments_markdown((Comment("2026-11-01 09:00", "Premier appel"),)) == "#### Commentaires\n- 2026-11-01 09:00 · Premier appel"


def test_a_comment_written_with_an_author_by_an_older_version_is_read_without_it():
    body = "#### Commentaires\n- **laurent** · 2026-11-01 09:00 · Premier appel\n  Suite\n- 2026-11-01 10:00 · Relancé"

    assert split_card_body(body)[2] == (Comment("2026-11-01 09:00", "Premier appel\nSuite"), Comment("2026-11-01 10:00", "Relancé"))

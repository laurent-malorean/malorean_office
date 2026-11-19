"""La réponse « enregistré » (la nouvelle version de la page) est décrite une seule fois pour tout ce qui s'enregistre."""

from wiki.api import crm, kanbans, mindmaps
from wiki.api.schemas import SavedOut


def test_the_saved_answer_is_the_same_for_a_board_a_crm_and_a_mind_map():
    assert crm.SavedOut is SavedOut
    assert kanbans.SavedOut is SavedOut
    assert mindmaps.SavedOut is SavedOut


def test_it_carries_the_new_version_only():
    assert SavedOut(version="abc123").model_dump() == {"version": "abc123"}


def test_a_checklist_and_a_comment_are_described_once_for_a_board_and_for_a_crm():
    from wiki.api.schemas import ChecklistIO, CommentIO
    from wiki.domain.card_body import Checklist, ChecklistItem, Comment

    assert crm.ChecklistIO is ChecklistIO and kanbans.ChecklistIO is ChecklistIO
    assert crm.CommentIO is CommentIO and kanbans.CommentIO is CommentIO
    checklist = Checklist("Préparation", (ChecklistItem("Slides", True), ChecklistItem("Répétition")))
    assert ChecklistIO.of(checklist).to_domain() == checklist
    comment = Comment("laurent", "2026-11-02 10:12", "Penser au micro")
    assert CommentIO.of(comment).to_domain() == comment
    assert CommentIO(text="Neuf").to_domain().text == "Neuf"  # auteur et date : ignorés pour un commentaire neuf (le wiki signe)

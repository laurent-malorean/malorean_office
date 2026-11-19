"""La réponse « enregistré » (la nouvelle version de la page) est décrite une seule fois pour tout ce qui s'enregistre."""

from wiki.api import crm, kanbans, mindmaps
from wiki.api.schemas import SavedOut


def test_the_saved_answer_is_the_same_for_a_board_a_crm_and_a_mind_map():
    assert crm.SavedOut is SavedOut
    assert kanbans.SavedOut is SavedOut
    assert mindmaps.SavedOut is SavedOut


def test_it_carries_the_new_version_only():
    assert SavedOut(version="abc123").model_dump() == {"version": "abc123"}

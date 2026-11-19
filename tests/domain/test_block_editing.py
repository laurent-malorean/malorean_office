import pytest

from wiki.domain.editing import (
    AmbiguousSection,
    SectionNotFound,
    replace_section,
    section_end,
    section_range,
    DeleteBlock,
    InsertBlock,
    InvalidBlockPosition,
    MoveBlock,
    ReplaceBlock,
    delete_block,
    insert_block,
    move_block,
    replace_block,
)

CHUNKS = ("a", "b", "c")


def test_insert_between_two_blocks():
    assert insert_block(CHUNKS, 1, "x") == ("a", "x", "b", "c")


def test_insert_at_the_start_and_at_the_end():
    assert insert_block(CHUNKS, 0, "x") == ("x", "a", "b", "c")
    assert insert_block(CHUNKS, 3, "x") == ("a", "b", "c", "x")


def test_insert_into_an_empty_page():
    assert insert_block((), 0, "x") == ("x",)


def test_inserting_nothing_changes_nothing():
    assert insert_block(CHUNKS, 1, "  \n ") == CHUNKS


def test_replace_a_block():
    assert replace_block(CHUNKS, 1, "x") == ("a", "x", "c")


def test_replacing_with_nothing_deletes_the_block():
    assert replace_block(CHUNKS, 1, "\n") == ("a", "c")


def test_delete_a_block():
    assert delete_block(CHUNKS, 0) == ("b", "c")


def test_move_up_and_down():
    assert move_block(CHUNKS, 1, -1) == ("b", "a", "c")
    assert move_block(CHUNKS, 1, +1) == ("a", "c", "b")


def test_moving_beyond_the_edges_changes_nothing():
    assert move_block(CHUNKS, 0, -1) == CHUNKS
    assert move_block(CHUNKS, 2, +1) == CHUNKS


def test_move_several_steps_like_a_drag_and_drop():
    assert move_block(CHUNKS, 0, 2) == ("b", "c", "a")
    assert move_block(CHUNKS, 2, -2) == ("c", "a", "b")


def test_moving_too_far_stops_at_the_edge():
    assert move_block(CHUNKS, 0, 10) == ("b", "c", "a")
    assert move_block(CHUNKS, 2, -10) == ("c", "a", "b")


@pytest.mark.parametrize(
    "operation",
    [
        lambda: insert_block(CHUNKS, 4, "x"),
        lambda: insert_block(CHUNKS, -1, "x"),
        lambda: replace_block(CHUNKS, 3, "x"),
        lambda: delete_block(CHUNKS, 3),
        lambda: move_block(CHUNKS, 5, 1),
    ],
)
def test_invalid_positions_are_refused(operation):
    with pytest.raises(InvalidBlockPosition):
        operation()


def test_commands_apply_the_operations():
    assert InsertBlock(1, "x").apply(CHUNKS) == ("a", "x", "b", "c")
    assert ReplaceBlock(0, "x").apply(CHUNKS) == ("x", "b", "c")
    assert DeleteBlock(2).apply(CHUNKS) == ("a", "b")
    assert MoveBlock(0, 1).apply(CHUNKS) == ("b", "a", "c")


def test_replace_several_consecutive_blocks_at_once():
    assert replace_block(CHUNKS, 0, "a\n  b", count=2) == ("a\n  b", "c")
    assert ReplaceBlock(1, "x", count=2).apply(CHUNKS) == ("a", "x")


def test_replacing_more_blocks_than_there_are_is_refused():
    with pytest.raises(InvalidBlockPosition):
        replace_block(CHUNKS, 2, "x", count=2)
    with pytest.raises(InvalidBlockPosition):
        replace_block(CHUNKS, 0, "x", count=0)


# --- Fin d'une section : là où se range le lien d'une sous-page créée « sous un titre » ---

PAGE = ("Intro.", "## FR", "Texte 1", "### Notes", "n", "## EN", "Text 1", "# Annexe", "a")


@pytest.mark.parametrize(
    ("title", "end"),
    [
        ("FR", 5),  # avant le titre suivant de même niveau ; ses sous-titres en font partie
        ("EN", 7),  # avant un titre de niveau supérieur
        ("Annexe", 9),  # jusqu'à la fin de la page
        ("Notes", 5),
        ("  fr ", 5),  # sans tenir compte des espaces ni des majuscules
        ("## FR", 5),  # avec les dièses du titre
    ],
)
def test_a_section_ends_before_the_next_heading_of_the_same_or_a_higher_level(title, end):
    assert section_end(PAGE, title) == end


def test_a_missing_section_is_refused():
    with pytest.raises(SectionNotFound, match="JP"):
        section_end(PAGE, "JP")


def test_an_ambiguous_section_is_refused():
    with pytest.raises(AmbiguousSection, match="FR"):
        section_end(("## FR", "a", "## FR", "b"), "FR")


@pytest.mark.parametrize(("title", "blocks"), [("FR", (2, 5)), ("Annexe", (8, 9)), ("Notes", (4, 5))])
def test_a_section_is_the_blocks_between_its_heading_and_its_end(title, blocks):
    assert section_range(PAGE, title) == blocks


def test_the_content_of_a_section_is_replaced_and_its_heading_kept():
    assert replace_section(PAGE, "FR", "Nouveau texte") == (
        "Intro.", "## FR", "Nouveau texte", "## EN", "Text 1", "# Annexe", "a",
    )


def test_an_empty_text_empties_the_section():
    assert replace_section(PAGE, "EN", "") == PAGE[:6] + PAGE[7:]

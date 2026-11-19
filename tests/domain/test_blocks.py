import pytest

from wiki.domain.model import CALLOUT_KINDS, Heading, Span, callout_kind


@pytest.mark.parametrize("level", [1, 5])
def test_heading_levels_go_from_1_to_5(level):
    assert Heading(level, (Span("x"),)).level == level


@pytest.mark.parametrize("level", [0, 6])
def test_heading_level_outside_1_to_5_is_rejected(level):
    with pytest.raises(ValueError):
        Heading(level, (Span("x"),))


def test_callout_kinds_follow_obsidian():
    assert set(CALLOUT_KINDS) == {
        "note", "abstract", "info", "todo", "tip", "success", "question",
        "warning", "failure", "danger", "bug", "example", "quote",
    }


def test_callout_aliases_resolve_to_a_kind():
    assert callout_kind("Hint") == "tip"
    assert callout_kind("caution") == "warning"
    assert callout_kind("cite") == "quote"
    assert callout_kind("nimporte") == "note"

import pytest

from wiki.domain.model import Heading, Span


@pytest.mark.parametrize("level", [1, 5])
def test_heading_levels_go_from_1_to_5(level):
    assert Heading(level, (Span("x"),)).level == level


@pytest.mark.parametrize("level", [0, 6])
def test_heading_level_outside_1_to_5_is_rejected(level):
    with pytest.raises(ValueError):
        Heading(level, (Span("x"),))

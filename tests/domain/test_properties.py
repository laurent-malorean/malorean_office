import pytest

from wiki.domain.model import InvalidProperty, clean_property


def test_a_property_is_a_name_and_a_one_line_text():
    assert clean_property("  source ", " https://exemple.org/a  ") == ("source", "https://exemple.org/a")
    assert clean_property("auteur", "Laurent\nD.") == ("auteur", "Laurent D.")


def test_an_empty_value_is_allowed():
    assert clean_property("source", "   ") == ("source", "")


@pytest.mark.parametrize("name", ["", "   ", "deux\nlignes", "title", "Title"])
def test_invalid_names_are_refused(name):
    with pytest.raises(InvalidProperty):
        clean_property(name, "x")

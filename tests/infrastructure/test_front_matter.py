"""En-tête des pages : propriétés lues et écrites avec la syntaxe d'Obsidian, le reste conservé tel quel."""

import datetime

import pytest

from wiki.domain.model import Property
from wiki.infrastructure.markdown_fs.front_matter import read_properties, with_property, without_property

HEADER = "---\ntitle: Ma page\ntags:\n  - a\n  - b\nsource: https://exemple.org\n---\n"


def test_properties_are_read_in_order_without_the_title():
    meta = {"title": "T", "source": "https://x.y", "vide": None, "tags": ["a", "b"], "nombre": 3,
            "fait": True, "date": datetime.date(2026, 10, 14)}

    assert read_properties(meta) == (
        Property("source", "https://x.y"),
        Property("vide", ""),
        Property("tags", "a, b", editable=False),
        Property("nombre", "3", editable=False),
        Property("fait", "true", editable=False),
        Property("date", "2026-10-14", editable=False),
    )


def test_changing_a_value_rewrites_only_its_line():
    assert with_property(HEADER, "source", "https://autre.org/page") == (
        "---\ntitle: Ma page\ntags:\n  - a\n  - b\nsource: https://autre.org/page\n---\n"
    )


def test_a_new_property_goes_at_the_end_of_the_header():
    assert with_property(HEADER, "auteur", "Laurent") == (
        "---\ntitle: Ma page\ntags:\n  - a\n  - b\nsource: https://exemple.org\nauteur: Laurent\n---\n"
    )


def test_a_page_without_header_gets_one():
    assert with_property("", "source", "https://x.y") == "---\nsource: https://x.y\n---\n"


@pytest.mark.parametrize(
    ("value", "line"),
    [
        ("", "source:"),  # vide, comme Obsidian
        ("texte: avec deux-points", "source: 'texte: avec deux-points'"),
        ("#pas un commentaire", "source: '#pas un commentaire'"),
        ("été", "source: été"),
        ("true", "source: 'true'"),  # reste un texte
    ],
)
def test_values_are_written_as_yaml_text(value, line):
    header = with_property("", "source", value)

    assert header == f"---\n{line}\n---\n"


def test_names_that_need_it_are_quoted():
    assert with_property("", "ma clé: x", "v") == "---\n'ma clé: x': v\n---\n"


def test_removing_a_property_removes_its_lines_only():
    assert without_property(HEADER, "tags") == "---\ntitle: Ma page\nsource: https://exemple.org\n---\n"
    assert without_property(HEADER, "absente") == HEADER

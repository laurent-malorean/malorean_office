"""La page la plus proche : ce que désigne un nom dans un lien Obsidian."""

from wiki.domain.model import PageId
from wiki.domain.obsidian_links import closest

SOURCE = PageId.parse("accueil/livre/chapitre")


def paths(*raw: str) -> list[tuple[str, ...]]:
    return [tuple(path.split("/")) for path in raw]


def test_a_sub_page_of_the_linking_page_comes_first():
    found = closest(SOURCE, ("Note",), paths("accueil/livre/Note", "accueil/livre/chapitre/Note", "accueil/Note"))
    assert found == ("accueil", "livre", "chapitre", "Note")


def test_then_a_page_beside_it_then_beside_a_parent_page():
    assert closest(SOURCE, ("Note",), paths("accueil/Note", "accueil/livre/Note")) == ("accueil", "livre", "Note")
    assert closest(SOURCE, ("Note",), paths("accueil/autre/Note", "accueil/Note")) == ("accueil", "Note")


def test_elsewhere_the_shortest_path_then_the_alphabetical_order():
    found = closest(SOURCE, ("Note",), paths("accueil/b/c/Note", "accueil/z/Note", "accueil/a/Note"))
    assert found == ("accueil", "a", "Note")


def test_the_name_ignores_capitals():
    assert closest(SOURCE, ("note",), paths("accueil/Note")) == ("accueil", "Note")


def test_a_name_with_a_path_designates_only_the_pages_whose_path_ends_so():
    candidates = paths("accueil/livre/chapitre/Note", "accueil/autre/Note")
    assert closest(SOURCE, ("autre", "Note"), candidates) == ("accueil", "autre", "Note")
    assert closest(SOURCE, ("accueil", "autre", "Note"), candidates) == ("accueil", "autre", "Note")


def test_no_page_of_that_name_designates_nothing():
    assert closest(SOURCE, ("Note",), paths("accueil/Autre")) is None

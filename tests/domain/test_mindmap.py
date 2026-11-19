"""Carte mentale : des racines placées librement, chacune portant un arbre de nœuds."""

import pytest

from wiki.domain.mindmap import MINDMAP_COLORS, InvalidMindMap, MindMap, Node, Root, is_mindmap
from wiki.domain.model import Page, PageId, Property


def test_a_page_is_a_mindmap_by_its_type_property():
    page = Page(PageId.parse("accueil/carte"), "Carte", ())

    assert is_mindmap(Page(page.id, page.title, (), properties=(Property("type", "mindmapping"),)))
    assert not is_mindmap(page)
    assert not is_mindmap(Page(page.id, page.title, (), properties=(Property("type", "note"),)))


def test_the_text_of_a_node_is_one_trimmed_line():
    assert Node("  Une\nidée  ").text == "Une idée"


def test_a_node_without_text_is_refused():
    with pytest.raises(InvalidMindMap):
        Node("  \n ")


def test_a_mindmap_has_any_number_of_roots():
    mindmap = MindMap((Root(Node("A", (Node("A1"),)), 10, 20), Root(Node("B"), 300, 40)))

    assert [r.node.text for r in mindmap.roots] == ["A", "B"]
    assert MindMap(()).roots == ()


def test_a_node_can_have_a_note_under_its_title():
    node = Node("Objectifs", note="- Gagner 10 clients\n- Avant **juin**\n\n")

    assert node.note == "- Gagner 10 clients\n- Avant **juin**"
    assert Node("Seul").note == ""


def test_a_node_can_have_one_of_the_obsidian_canvas_colors():
    assert Node("Objectifs", color="rouge").color == "rouge"
    assert Node("Objectifs").color == ""
    assert MINDMAP_COLORS == ("rouge", "orange", "jaune", "vert", "cyan", "violet")
    with pytest.raises(InvalidMindMap):
        Node("Objectifs", color="fuchsia")

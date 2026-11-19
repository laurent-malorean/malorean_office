"""Format d'une carte mentale : une liste à puces (l'arbre), et la place des racines dans l'en-tête."""

from wiki.domain.mindmap import MindMap, Node, Root
from wiki.infrastructure.markdown_fs.mindmap_format import mindmap_file, read_mindmap

FILE = """---
title: Lancement
type: mindmapping
racines: [{x: 120, y: 80}, {x: 640, y: 300}]
---
- Objectifs
  - Clients **pro**
    - PME
  - Voir [Architecture](architecture.md)
- Risques
"""

MINDMAP = MindMap((
    Root(Node("Objectifs", (Node("Clients **pro**", (Node("PME"),)), Node("Voir [Architecture](architecture.md)"))), 120, 80),
    Root(Node("Risques"), 640, 300),
))


def test_the_bullet_list_is_the_tree_and_the_header_places_the_roots():
    assert read_mindmap(FILE) == MINDMAP


def test_a_mindmap_is_written_back_to_the_same_file():
    assert mindmap_file(FILE, MINDMAP) == FILE


def test_writing_keeps_the_other_properties_and_replaces_the_tree():
    changed = MindMap((Root(Node("Seule idée"), 5, 6),))

    assert mindmap_file(FILE, changed) == (
        "---\ntitle: Lancement\ntype: mindmapping\nracines: [{x: 5, y: 6}]\n---\n- Seule idée\n"
    )


def test_a_new_mindmap_without_roots_yet():
    assert read_mindmap("---\ntitle: Carte\ntype: mindmapping\n---\n") == MindMap(())


def test_roots_without_place_are_placed_one_under_the_other():
    mindmap = read_mindmap("- A\n- B\n")

    assert [(r.x, r.y) for r in mindmap.roots] == [(0, 0), (0, 160)]


def test_other_lists_markers_and_indents_are_read():
    assert read_mindmap("* A\n    + A1\n\tB?\n- B\n") == MindMap((Root(Node("A", (Node("A1"),)), 0, 0), Root(Node("B"), 0, 160)))


NOTES_FILE = """---
title: Lancement
type: mindmapping
racines: [{x: 0, y: 0}]
---
- Objectifs
  > - Gagner 10 clients
  > - Avant **juin**
  >
  > Fin de la note.
  - Clients pro
    > Une note d'enfant.
"""

NOTES = MindMap((
    Root(Node("Objectifs", (Node("Clients pro", note="Une note d'enfant."),),
              note="- Gagner 10 clients\n- Avant **juin**\n\nFin de la note."), 0, 0),
))


def test_the_note_of_a_node_is_a_quote_under_it():
    assert read_mindmap(NOTES_FILE) == NOTES


def test_notes_are_written_back_as_quotes():
    assert mindmap_file(NOTES_FILE, NOTES) == NOTES_FILE


COLORS_FILE = """---
title: Lancement
type: mindmapping
racines: [{x: 0, y: 0}]
---
- Objectifs <!-- couleur: rouge -->
  > Une note.
  - Clients pro <!-- couleur: vert -->
  - Partenaires
"""

COLORS = MindMap((
    Root(Node("Objectifs", (Node("Clients pro", color="vert"), Node("Partenaires")), note="Une note.", color="rouge"), 0, 0),
))


def test_the_color_of_a_node_is_a_comment_at_the_end_of_its_title():
    assert read_mindmap(COLORS_FILE) == COLORS


def test_colors_are_written_back_as_comments():
    assert mindmap_file(COLORS_FILE, COLORS) == COLORS_FILE


def test_an_unknown_color_is_ignored():
    assert read_mindmap("- A <!-- couleur: fuchsia -->\n").roots[0].node == Node("A")

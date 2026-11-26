"""Le fichier d'une carte mentale est iso avec celui de Malorean Notes : l'enregistrement ne perd aucune ligne qu'il ne
comprend pas, ne réécrit que ce que le geste change, et un geste sans effet rend le fichier tel quel."""

import difflib
from dataclasses import replace
from pathlib import Path

from wiki.domain.mindmap import MindMap, Root, add_node, delete_node, move_node, update_node
from wiki.infrastructure.markdown_fs.mindmap_format import mindmap_file, read_mindmap

NOTES_FILE = Path(__file__).parent / "fichiers" / "carte-mentale-notes.md"

UNKNOWN = """---
type: mindmapping
tags: [a, b]
inconnue: 1
racines: [{x: 10, y: 20}, {x: 30, y: 40}]
---
# Mon titre

Un paragraphe libre.

## Un autre titre

- Clients
  Texte en retrait, ni puce ni citation
  - Enfant <!-- couleur: vert -->

| a | b |
|---|---|
| 1 | 2 |

```
du code
```
- Calendrier
"""


def written(file: str, change) -> str:
    return mindmap_file(file, change(read_mindmap(file)))


def changed_lines(before: str, after: str) -> list[str]:
    return [line for line in difflib.unified_diff(before.split("\n"), after.split("\n"), lineterm="", n=0)
            if line[:1] in "+-" and line[:3] not in ("+++", "---")]


def test_a_gesture_without_effect_returns_the_file_as_it_was():
    for file in (UNKNOWN, UNKNOWN.rstrip("\n"), NOTES_FILE.read_text(encoding="utf-8")):
        assert mindmap_file(file, read_mindmap(file)) == file


def test_the_complete_example_of_notes_is_read_then_written_identically():
    file = NOTES_FILE.read_text(encoding="utf-8")

    assert written(file, lambda m: m) == file


def test_after_a_color_change_only_that_line_of_the_notes_example_changes():
    file = NOTES_FILE.read_text(encoding="utf-8")

    after = written(file, lambda m: update_node(m, (0, 0, 0), color="jaune"))

    assert changed_lines(file, after) == [
        "-    - Zéro panne <!-- couleur: violet -->",
        "+    - Zéro panne <!-- couleur: jaune -->",
    ]


def test_after_a_detail_change_only_the_detail_of_that_node_changes():
    file = NOTES_FILE.read_text(encoding="utf-8")

    after = written(file, lambda m: update_node(m, (0, 0, 0), note="Un autre détail."))

    assert changed_lines(file, after) == [
        "-      > - Éviter les arrêts imprévus",
        "+      > Un autre détail.",
    ]


def test_after_a_move_only_the_moved_branch_of_the_notes_example_changes():
    file = NOTES_FILE.read_text(encoding="utf-8")

    after = written(file, lambda m: move_node(m, (0, 0, 2), (0, 1))[0])  # « Zéro accident » sous « Indicateur TRS »

    removed = [line for line in changed_lines(file, after) if line.startswith("-")]
    assert removed == ["-    - Zéro accident <!-- couleur: violet -->", "-      > - Protéger les personnes et l'environnement"]
    assert after.startswith(file[: file.index("    - Zéro accident")])
    assert read_mindmap(after).roots[0].node.children[1].children[-1].text == "Zéro accident"


def test_what_the_application_does_not_understand_is_kept_where_it_was():
    after = written(UNKNOWN, lambda m: update_node(m, (0, 0), color="rouge"))

    assert after == UNKNOWN.replace("  - Enfant <!-- couleur: vert -->", "  - Enfant <!-- couleur: rouge -->")


def test_a_deleted_node_leaves_the_lines_around_it():
    after = written(UNKNOWN, lambda m: delete_node(m, (0, 0)))

    assert after == UNKNOWN.replace("  - Enfant <!-- couleur: vert -->\n", "")


def test_a_new_node_is_added_after_the_last_one():
    after = written(UNKNOWN, lambda m: add_node(m, (1,), "Lancement")[0])

    assert after == UNKNOWN + "  - Lancement\n"


def test_a_new_node_follows_the_indentation_of_the_file():
    file = "---\ntype: mindmapping\n---\n- A\n    - A1\n    - A2\n- B\n"

    after = written(file, lambda m: add_node(m, (0,), "A3")[0])

    assert after == "---\ntype: mindmapping\n---\n- A\n    - A1\n    - A2\n    - A3\n- B\n"


def test_a_changed_title_keeps_the_marker_and_the_unknown_color_of_its_line():
    file = "---\ntype: mindmapping\n---\n* Clients <!-- couleur: fuchsia -->\n"

    assert read_mindmap(file).roots[0].node.color == ""
    assert written(file, lambda m: update_node(m, (0,), text="Prospects")) == file.replace("Clients", "Prospects")


def test_an_unknown_color_stays_in_the_file_until_another_one_is_chosen():
    file = "---\ntype: mindmapping\n---\n- Clients <!-- couleur: fuchsia -->\n- Autre\n"

    assert written(file, lambda m: update_node(m, (1,), color="rouge")).startswith(file.split("- Autre")[0])
    assert written(file, lambda m: update_node(m, (0,), color="jaune")) == file.replace("fuchsia", "jaune")


def test_a_node_without_color_loses_its_color_comment_when_none_is_chosen():
    file = "---\ntype: mindmapping\n---\n- Clients <!-- couleur: vert -->\n"

    assert written(file, lambda m: update_node(m, (0,), color="")) == "---\ntype: mindmapping\n---\n- Clients\n"


def test_default_places_are_not_written_when_nothing_asks_for_them():
    file = "---\ntype: mindmapping\n---\n- A\n- B\n"

    assert written(file, lambda m: update_node(m, (1,), color="vert")) == file.replace("- B", "- B <!-- couleur: vert -->")


def test_a_moved_root_gets_its_places_written():
    file = "---\ntype: mindmapping\n---\n- A\n- B\n"

    def move(mindmap: MindMap) -> MindMap:
        return MindMap((mindmap.roots[0], replace(mindmap.roots[1], x=40.5, y=300)))

    assert written(file, move) == "---\ntype: mindmapping\nracines: [{x: 0, y: 0}, {x: 40.5, y: 300}]\n---\n- A\n- B\n"


def test_a_new_root_is_written_with_its_place_and_the_other_properties_stay():
    after = written(UNKNOWN, lambda m: MindMap((*m.roots, Root(read_mindmap("- Neuf\n").roots[0].node, 5, 6))))

    assert after.startswith("---\ntype: mindmapping\ntags: [a, b]\ninconnue: 1\nracines: [{x: 10, y: 20}, {x: 30, y: 40}, {x: 5, y: 6}]\n---\n")
    assert after.endswith("- Calendrier\n- Neuf\n")


def test_a_bullet_with_only_a_color_is_not_a_node_but_is_kept():
    file = "---\ntype: mindmapping\n---\n- <!-- couleur: rouge -->\n- A\n"

    assert read_mindmap(file).roots[0].node.text == "A"
    assert written(file, lambda m: m) == file
    assert written(file, lambda m: update_node(m, (0,), color="vert")) == file.replace("- A", "- A <!-- couleur: vert -->")


def test_an_old_cyan_color_is_read_as_turquoise_and_stays_cyan_in_the_file():
    file = "---\ntype: mindmapping\n---\n- Clients <!-- couleur: cyan -->\n- Autre\n"

    assert read_mindmap(file).roots[0].node.color == "turquoise"
    assert written(file, lambda m: m) == file
    assert written(file, lambda m: update_node(m, (1,), color="rose")) == file.replace("- Autre", "- Autre <!-- couleur: rose -->")


def test_a_color_name_is_read_with_any_case_and_spaces():
    assert read_mindmap("- A <!--couleur:ARDOISE-->\n").roots[0].node.color == "ardoise"
    assert read_mindmap("- A <!--  Couleur :  Marron  -->\n").roots[0].node.color == "marron"

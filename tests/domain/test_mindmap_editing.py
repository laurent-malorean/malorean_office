"""Modifier une carte nœud par nœud (pour une IA) : ajouter, modifier, déplacer, supprimer, sans toucher au reste.
Un nœud se désigne par son chemin : (0,) la première racine, (0, 1) son deuxième enfant…"""

import pytest

from wiki.domain.mindmap import (
    InvalidMindMap,
    MindMap,
    Node,
    NodeNotFound,
    Root,
    add_node,
    delete_node,
    move_node,
    parse_node_path,
    update_node,
)

MAP = MindMap((
    Root(Node("Objectifs", (Node("Clients", (Node("PME"),)), Node("Partenaires"))), 100, 50),
    Root(Node("Risques"), 100, 400),
))


def test_a_node_path_is_written_with_dots():
    assert parse_node_path("0.1") == (0, 1)
    for wrong in ("", "a", "0..1", "-1", "0.x"):
        with pytest.raises(NodeNotFound):
            parse_node_path(wrong)


def test_a_child_is_added_at_the_end_of_its_parent():
    changed, path = add_node(MAP, (0, 0), "ETI", note="Taille moyenne", color="vert")

    assert path == (0, 0, 1)
    assert changed.roots[0].node.children[0].children[1] == Node("ETI", note="Taille moyenne", color="vert")
    assert changed.roots[1] == MAP.roots[1]


def test_a_new_root_goes_under_the_lowest_root():
    changed, path = add_node(MAP, None, "Budget")

    assert path == (2,)
    assert changed.roots[2] == Root(Node("Budget"), 100, 560)
    assert add_node(MindMap(()), None, "Première")[0].roots == (Root(Node("Première"), 0, 0),)


def test_only_the_given_fields_of_a_node_change():
    changed = update_node(MAP, (0, 0), note="Cible principale", color="rouge")

    assert changed.roots[0].node.children[0] == Node("Clients", (Node("PME"),), "Cible principale", "rouge")
    renamed = update_node(changed, (0, 0), text="Clients pro", color="")
    assert renamed.roots[0].node.children[0] == Node("Clients pro", (Node("PME"),), "Cible principale")


def test_a_node_moves_with_its_branch_under_another_parent_or_as_a_root():
    under, path = move_node(MAP, (0, 0), (1,))
    assert under.roots[0].node.children == (Node("Partenaires"),)
    assert under.roots[1].node.children == (Node("Clients", (Node("PME"),)),)
    assert path == (1, 0)

    root, path = move_node(MAP, (0, 1), None)
    assert root.roots[2] == Root(Node("Partenaires"), 100, 560) and path == (2,)


def test_a_root_moved_under_a_node_leaves_the_roots():
    changed, path = move_node(MAP, (1,), (0, 1))

    assert len(changed.roots) == 1
    assert changed.roots[0].node.children[1] == Node("Partenaires", (Node("Risques"),))
    assert path == (0, 1, 0)


def test_the_path_of_a_moved_node_follows_the_shift_of_its_new_parent():
    changed, path = move_node(MAP, (0,), (1,))  # « Risques » devient la première racine

    assert changed.roots[0].node == Node("Risques", (MAP.roots[0].node,))
    assert path == (0, 0)


def test_a_node_cannot_go_into_its_own_branch():
    with pytest.raises(InvalidMindMap):
        move_node(MAP, (0,), (0, 0, 0))


def test_a_node_is_deleted_with_its_branch():
    changed = delete_node(MAP, (0, 0))

    assert changed.roots[0].node.children == (Node("Partenaires"),)
    assert delete_node(MAP, (1,)).roots == MAP.roots[:1]


@pytest.mark.parametrize("path", [(5,), (0, 9), (0, 0, 0, 0)])
def test_an_unknown_node_is_refused(path):
    with pytest.raises(NodeNotFound):
        update_node(MAP, path, text="x")
    with pytest.raises(NodeNotFound):
        add_node(MAP, path, "x")

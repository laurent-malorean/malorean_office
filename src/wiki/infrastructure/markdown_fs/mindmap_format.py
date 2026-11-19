"""Une carte mentale en Markdown, lisible telle quelle (et dans Obsidian) :

    ---
    title: Lancement
    type: mindmapping
    racines: [{x: 120, y: 80}, {x: 640, y: 300}]
    ---
    - Objectifs           ← une puce de premier niveau : une racine
      - Clients **pro**   ← une sous-puce : un enfant
    - Risques

La place de chaque racine est dans l'en-tête, dans l'ordre des racines. Ce qui n'est pas une puce est ignoré.
"""

from __future__ import annotations

import re

from wiki.domain.mindmap import MindMap, Node, Root
from wiki.infrastructure.markdown_fs.front_matter import with_yaml_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header

ROOTS_PROPERTY = "racines"
_ROOT_SPACING = 160  # écart vertical entre racines sans place
_ITEM = re.compile(r"^([ \t]*)[-*+][ \t]+(.*\S)[ \t]*$")
_INDENT = "  "


def read_mindmap(file: str) -> MindMap:
    meta, body = split_front_matter(file)
    trees = _trees(body)
    places = meta.get(ROOTS_PROPERTY)
    places = places if isinstance(places, list) else []
    roots = []
    for index, tree in enumerate(trees):
        place = places[index] if index < len(places) and isinstance(places[index], dict) else {}
        x, y = _number(place.get("x"), 0), _number(place.get("y"), index * _ROOT_SPACING)
        roots.append(Root(tree, x, y))
    return MindMap(tuple(roots))


def mindmap_file(file: str, mindmap: MindMap) -> str:
    """Le fichier de la carte, mis à jour : la liste et la place des racines changent, le reste de l'en-tête reste."""
    header, _ = split_header(file)
    places = [{"x": _plain(r.x), "y": _plain(r.y)} for r in mindmap.roots]
    header = with_yaml_property(header, ROOTS_PROPERTY, places)
    lines = [line for root in mindmap.roots for line in _lines(root.node, 0)]
    return header + "".join(f"{line}\n" for line in lines)


def _trees(body: str) -> list[Node]:
    """Les arbres de la liste à puces : la profondeur d'une puce vient de son retrait, comparé à ceux du dessus."""
    items: list[tuple[int, str]] = []
    for line in body.split("\n"):
        match = _ITEM.match(line)
        if match:
            items.append((len(match[1].expandtabs(4)), match[2]))
    position = 0

    def children_of(indent: int) -> list[Node]:
        """Les nœuds à partir de position dont le retrait dépasse indent, chacun avec ses propres enfants."""
        nonlocal position
        nodes: list[Node] = []
        while position < len(items) and items[position][0] > indent:
            own, text = items[position]
            position += 1
            nodes.append(Node(text, tuple(children_of(own))))
        return nodes

    return children_of(-1)


def _lines(node: Node, depth: int) -> list[str]:
    return [f"{_INDENT * depth}- {node.text}", *(line for child in node.children for line in _lines(child, depth + 1))]


def _number(value: object, default: float) -> float:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def _plain(value: float) -> float | int:
    return int(value) if float(value).is_integer() else round(value, 1)


"""Carte mentale : un type de page du wiki. Des racines placées librement sur la surface, chacune portant un arbre
de nœuds ; les enfants se rangent d'eux-mêmes à côté de leur parent (seule la place des racines est gardée).
Une carte n'a pas de sous-pages."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from wiki.domain.crm import PROJECT_COLORS
from wiki.domain.model import Page, PageType, page_type

MINDMAP_TYPE = "mindmapping"
# La place des racines, dans l'en-tête : gérée par la carte, pas une propriété qu'on modifie à la main.
ROOTS_PROPERTY = "racines"
# Les 10 couleurs de la palette des projets du CRM, les mêmes que dans Malorean Notes (noms et valeurs).
MINDMAP_COLORS = PROJECT_COLORS
# L'ancienne palette (celle des canevas Obsidian) : « cyan » s'affiche comme turquoise.
LEGACY_COLORS = {"cyan": "turquoise"}


def mindmap_color(name: str) -> str:
    """Une couleur de la palette d'après son nom écrit dans un fichier (majuscules et espaces ne comptent pas) ; vide si
    elle est inconnue."""
    name = name.strip().lower()
    name = LEGACY_COLORS.get(name, name)
    return name if name in MINDMAP_COLORS else ""


class InvalidMindMap(ValueError):
    pass


class NotAMindMap(ValueError):
    pass


def is_mindmap(page: Page) -> bool:
    return page_type(page) == MINDMAP_TYPE


PAGE_TYPE = PageType(MINDMAP_TYPE, "une carte mentale", {
    ROOTS_PROPERTY: f"« {ROOTS_PROPERTY} » garde la place des racines de la carte : elle change dans la carte",
})


@dataclass(frozen=True)
class Node:
    """Un nœud : son titre (une ligne ; mise en forme et liens Markdown permis), ses enfants, une note
    facultative sous le titre (du Markdown sur plusieurs lignes : puces, paragraphes…) et une couleur facultative
    (l'une de MINDMAP_COLORS ; elle ne vaut que pour ce nœud)."""

    text: str
    children: tuple[Node, ...] = ()
    note: str = ""
    color: str = ""

    def __post_init__(self) -> None:
        text = " ".join(self.text.split())
        if not text:
            raise InvalidMindMap("un nœud doit avoir un texte")
        object.__setattr__(self, "color", LEGACY_COLORS.get(self.color, self.color))
        if self.color and self.color not in MINDMAP_COLORS:
            raise InvalidMindMap(f"couleur inconnue : {self.color} (au choix : {', '.join(MINDMAP_COLORS)})")
        object.__setattr__(self, "text", text)
        object.__setattr__(self, "note", "\n".join(line.rstrip() for line in self.note.strip("\n").split("\n")).strip("\n"))


@dataclass(frozen=True)
class Root:
    """Une racine et sa place sur la surface."""

    node: Node
    x: float
    y: float


@dataclass(frozen=True)
class MindMap:
    roots: tuple[Root, ...]


# --- Modifier une carte nœud par nœud : un nœud se désigne par son chemin, (0,) la première racine, (0, 1) son
# deuxième enfant… Chaque opération rend une nouvelle carte ; le reste de la carte ne change pas. ---

Path = tuple[int, ...]
ROOT_SPACING = 160  # sous la racine la plus basse, pour une nouvelle racine


class NodeNotFound(LookupError):
    pass


def parse_node_path(text: str) -> Path:
    """« 0.1 » → (0, 1)."""
    parts = text.split(".")
    if not all(part.isdigit() for part in parts):
        raise NodeNotFound(text)
    return tuple(int(part) for part in parts)


def node_at(mindmap: MindMap, path: Path) -> Node:
    if not path or not 0 <= path[0] < len(mindmap.roots):
        raise NodeNotFound(_written(path))
    node = mindmap.roots[path[0]].node
    for index in path[1:]:
        if not 0 <= index < len(node.children):
            raise NodeNotFound(_written(path))
        node = node.children[index]
    return node


def add_node(mindmap: MindMap, parent: Path | None, text: str, note: str = "", color: str = "") -> tuple[MindMap, Path]:
    """Ajoute un nœud à la fin des enfants de parent, ou une nouvelle racine (parent None) ; rend aussi son chemin."""
    node = Node(text, (), note, color)
    if parent is None:
        return MindMap((*mindmap.roots, _new_root(mindmap, node))), (len(mindmap.roots),)
    return _append_node(mindmap, parent, node)


def _append_node(mindmap: MindMap, parent: Path, node: Node) -> tuple[MindMap, Path]:
    """Range un nœud déjà fait (avec sa branche) à la fin des enfants de parent ; rend aussi son chemin."""
    count = len(node_at(mindmap, parent).children)
    return _with(mindmap, parent, lambda p: replace(p, children=(*p.children, node))), (*parent, count)


def update_node(
    mindmap: MindMap, path: Path, text: str | None = None, note: str | None = None, color: str | None = None
) -> MindMap:
    """Change le titre, la note ou la couleur d'un nœud (ce qui est donné ; « » retire la note ou la couleur)."""
    changes = {k: v for k, v in (("text", text), ("note", note), ("color", color)) if v is not None}
    node_at(mindmap, path)
    return _with(mindmap, path, lambda node: replace(node, **changes))


def move_node(mindmap: MindMap, path: Path, new_parent: Path | None) -> tuple[MindMap, Path]:
    """Range un nœud, avec sa branche, à la fin des enfants de new_parent, ou en racine (new_parent None) ; rend
    aussi son nouveau chemin."""
    node = node_at(mindmap, path)
    if new_parent is not None:
        node_at(mindmap, new_parent)
        if new_parent[: len(path)] == path:
            raise InvalidMindMap("un nœud ne peut pas aller dans sa propre branche")
    without = delete_node(mindmap, path)
    if new_parent is None:
        return MindMap((*without.roots, _new_root(without, node))), (len(without.roots),)
    # Le nœud retiré peut décaler le chemin du nouveau parent (un frère placé avant lui, ou avant un ancêtre).
    level = len(path) - 1
    target = list(new_parent)
    if target[:level] == list(path[:level]) and len(target) > level and target[level] > path[level]:
        target[level] -= 1
    return _append_node(without, tuple(target), node)


def delete_node(mindmap: MindMap, path: Path) -> MindMap:
    """Supprime un nœud avec sa branche."""
    node_at(mindmap, path)
    if len(path) == 1:
        return MindMap(mindmap.roots[: path[0]] + mindmap.roots[path[0] + 1 :])
    index = path[-1]
    return _with(mindmap, path[:-1], lambda p: replace(p, children=p.children[:index] + p.children[index + 1 :]))


def _with(mindmap: MindMap, path: Path, change: Callable[[Node], Node]) -> MindMap:
    """La carte où le nœud de ce chemin est remplacé par change(nœud)."""

    def rebuild(node: Node, rest: Path) -> Node:
        if not rest:
            return change(node)
        children = list(node.children)
        children[rest[0]] = rebuild(children[rest[0]], rest[1:])
        return replace(node, children=tuple(children))

    roots = list(mindmap.roots)
    roots[path[0]] = replace(roots[path[0]], node=rebuild(roots[path[0]].node, path[1:]))
    return MindMap(tuple(roots))


def _new_root(mindmap: MindMap, node: Node) -> Root:
    if not mindmap.roots:
        return Root(node, 0, 0)
    lowest = max(mindmap.roots, key=lambda root: root.y)
    return Root(node, lowest.x, lowest.y + ROOT_SPACING)


def _written(path: Path) -> str:
    return ".".join(map(str, path))

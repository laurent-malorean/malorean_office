"""Carte mentale : un type de page du wiki. Des racines placées librement sur la surface, chacune portant un arbre
de nœuds ; les enfants se rangent d'eux-mêmes à côté de leur parent (seule la place des racines est gardée).
Une carte n'a pas de sous-pages."""

from __future__ import annotations

from dataclasses import dataclass

from wiki.domain.model import Page

TYPE_PROPERTY = "type"
MINDMAP_TYPE = "mindmapping"
# Les couleurs des canevas Obsidian, dans leur ordre (1 à 6).
MINDMAP_COLORS = ("rouge", "orange", "jaune", "vert", "cyan", "violet")


class InvalidMindMap(ValueError):
    pass


class NotAMindMap(ValueError):
    pass


class MindMapHasNoSubPages(ValueError):
    pass


def is_mindmap(page: Page) -> bool:
    return any(p.name == TYPE_PROPERTY and p.value == MINDMAP_TYPE for p in page.properties)


def check_can_have_sub_pages(page: Page) -> None:
    if is_mindmap(page):
        raise MindMapHasNoSubPages(f"« {page.title} » est une carte mentale : elle n'a pas de sous-pages")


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

"""Carte mentale : un type de page du wiki. Des racines placées librement sur la surface, chacune portant un arbre
de nœuds ; les enfants se rangent d'eux-mêmes à côté de leur parent (seule la place des racines est gardée).
Une carte n'a pas de sous-pages."""

from __future__ import annotations

from dataclasses import dataclass

from wiki.domain.model import Page

TYPE_PROPERTY = "type"
MINDMAP_TYPE = "mindmapping"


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
    """Un nœud : une ligne de texte (mise en forme et liens Markdown permis), et ses enfants."""

    text: str
    children: tuple[Node, ...] = ()

    def __post_init__(self) -> None:
        text = " ".join(self.text.split())
        if not text:
            raise InvalidMindMap("un nœud doit avoir un texte")
        object.__setattr__(self, "text", text)


@dataclass(frozen=True)
class Root:
    """Une racine et sa place sur la surface."""

    node: Node
    x: float
    y: float


@dataclass(frozen=True)
class MindMap:
    roots: tuple[Root, ...]

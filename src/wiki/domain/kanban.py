"""Kanban : un type de page du wiki, comme Trello. Des colonnes (leur liste dans la page du tableau) et des cartes, chacune une
page à elle sous son tableau : un titre, sa colonne, son rang (sa place dans la colonne), une description (Markdown), une ou
plusieurs checklists, des commentaires (signés et datés), une couleur, une échéance et des tags facultatifs. Le texte de la page
d'une carte est le corps commun aux cartes et aux actions du CRM (card_body.py)."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from typing import TypeVar

from wiki.domain.board_columns import column_names
from wiki.domain.card_body import (
    Checklist, Comment, InvalidCard, card_body, clean_block, clean_tags, one_line, rank_from, rank_value, split_card_body,
    tags_from, tags_value,
)
from wiki.domain.days import is_day
from wiki.domain.model import CANVAS_COLORS, TYPE_PROPERTY, Page, PageType, page_type

KANBAN_TYPE = "kanban"
CARD_TYPE = "kanban-carte"
DEFAULT_COLUMNS = ("À faire", "En cours", "Fait")
COLUMNS_PROPERTY = "colonnes"  # sur la page du tableau : ses colonnes, dans l'ordre
# Les propriétés de la page d'une carte. Celles de la colonne et du rang sont toujours là ; les autres seulement si la carte
# a la valeur.
COLUMN_PROPERTY = "colonne"
RANK_PROPERTY = "rang"
COLOR_PROPERTY = "couleur"
DUE_PROPERTY = "echeance"
TAGS_PROPERTY = "tags"
OPTIONAL_CARD_PROPERTIES = (COLOR_PROPERTY, DUE_PROPERTY, TAGS_PROPERTY)
PAGE_TYPE = PageType(KANBAN_TYPE, "un tableau Kanban", {COLUMNS_PROPERTY: f"« {COLUMNS_PROPERTY} » se change dans le tableau"})
# Les champs d'une carte se changent dans le tableau : à la main, une valeur invalide la rendrait illisible.
CARD_PAGE_TYPE = PageType(CARD_TYPE, "une carte de Kanban", {
    name: f"« {name} » se change dans le tableau" for name in (COLUMN_PROPERTY, RANK_PROPERTY, *OPTIONAL_CARD_PROPERTIES)
})


class InvalidBoard(InvalidCard):
    pass


class NotABoard(ValueError):
    pass


class NotACard(ValueError):
    pass


def is_kanban(page: Page) -> bool:
    return page_type(page) == KANBAN_TYPE


def is_card(page: Page) -> bool:
    return page_type(page) == CARD_TYPE


@dataclass(frozen=True)
class Card:
    title: str
    description: str = ""
    checklists: tuple[Checklist, ...] = ()
    comments: tuple[Comment, ...] = ()
    color: str = ""
    due: str = ""  # l'échéance : un jour « AAAA-MM-JJ », facultatif
    tags: tuple[str, ...] = ()  # des mots courts, un par étiquette ; sans doublon (la casse ne compte pas)
    column: str = ""  # le titre de sa colonne
    rank: int | None = None  # sa place dans sa colonne ; None : après les cartes classées

    def __post_init__(self) -> None:
        object.__setattr__(self, "title", one_line(self.title, "une carte", InvalidBoard))
        object.__setattr__(self, "description", clean_block(self.description))
        if self.color and self.color not in CANVAS_COLORS:
            raise InvalidBoard(f"couleur inconnue : {self.color} (au choix : {', '.join(CANVAS_COLORS)})")
        object.__setattr__(self, "tags", clean_tags(tuple(self.tags), InvalidBoard))
        if self.due and not is_day(self.due):
            raise InvalidBoard(f"échéance invalide : {self.due} (au format 2026-10-26)")
        object.__setattr__(self, "column", " ".join(self.column.split()))


@dataclass(frozen=True)
class Column:
    """Une colonne du tableau, avec ses cartes dans l'ordre (des cartes, ou ce qui en porte une : card_of)."""

    title: str
    cards: tuple = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "title", one_line(self.title, "une colonne", InvalidBoard))


@dataclass(frozen=True)
class Board:
    columns: tuple[Column, ...]


def check_columns(names: Sequence[str]) -> tuple[str, ...]:
    """Les colonnes d'un tableau, nettoyées ; InvalidBoard si l'une est vide, sur plusieurs lignes ou en double."""
    return column_names(names, InvalidBoard)


T = TypeVar("T")


def board_of(columns: Sequence[str], cards: Iterable[T], card_of: Callable[[T], Card] = lambda c: c) -> Board:
    """Le tableau : ses colonnes dans l'ordre, chacune avec ses cartes par rang (les cartes sans rang ensuite, dans l'ordre
    donné). Une carte dont la colonne n'existe plus (page écrite à la main) va dans la première : elle ne disparaît pas."""
    items = list(cards)
    column_of = lambda item: card_of(item).column if card_of(item).column in columns else columns[0]  # noqa: E731
    by_rank = lambda indexed: (card_of(indexed[1]).rank is None, card_of(indexed[1]).rank or 0, indexed[0])  # noqa: E731
    return Board(tuple(
        Column(title, tuple(item for _, item in sorted(((i, c) for i, c in enumerate(items) if column_of(c) == title), key=by_rank)))
        for title in columns
    ))


def changed_card(before: Card, after: Card) -> Card:
    """La carte modifiée dans sa fenêtre : sa colonne et son rang restent (ils changent quand on la déplace)."""
    return replace(after, column=before.column, rank=before.rank)


# --- La page d'une carte : ses champs en propriétés, son corps en texte ---


def card_properties(card: Card) -> dict[str, str]:
    """Les propriétés de la page d'une carte (son type d'abord) ; sans couleur, échéance ni tag, la page n'a pas la propriété."""
    values = {COLUMN_PROPERTY: card.column, RANK_PROPERTY: rank_value(card.rank), COLOR_PROPERTY: card.color,
              DUE_PROPERTY: card.due, TAGS_PROPERTY: tags_value(card.tags)}
    return {TYPE_PROPERTY: CARD_TYPE, **{name: value for name, value in values.items() if value or name == COLUMN_PROPERTY}}


def card_from(properties: dict[str, str], title: str, body: str) -> Card:
    """La carte d'après les propriétés et le texte de sa page. Une couleur ou une échéance écrites à la main hors des règles
    sont ignorées : la carte reste lisible."""
    color = properties.get(COLOR_PROPERTY, "").strip()
    due = properties.get(DUE_PROPERTY, "").strip()
    description, checklists, comments = split_card_body(body)
    return Card(title, description, checklists, comments, color if color in CANVAS_COLORS else "", due if is_day(due) else "",
                tags_from(properties.get(TAGS_PROPERTY, "")), properties.get(COLUMN_PROPERTY, ""),
                rank_from(properties.get(RANK_PROPERTY, "")))


def card_of(page: Page) -> Card:
    return card_from({p.name: p.value for p in page.properties}, page.title, page.markdown)


def card_text(card: Card) -> str:
    return card_body(card.description, card.checklists, card.comments)

"""Kanban : un type de page du wiki, comme Trello. Des colonnes de cartes ; une carte a un titre, une description
(Markdown), une ou plusieurs checklists, des commentaires (signés et datés) et une couleur facultative."""

from __future__ import annotations

from dataclasses import dataclass, replace

from wiki.domain.card_body import Checklist, Comment, InvalidCard, clean_block, clean_tags, forbid_foreign_removals, one_line, sign_comment
from wiki.domain.days import is_day
from wiki.domain.model import CANVAS_COLORS, Page, PageType, page_type

KANBAN_TYPE = "kanban"
DEFAULT_COLUMNS = ("À faire", "En cours", "Fait")
PAGE_TYPE = PageType(KANBAN_TYPE, "un tableau Kanban")


class InvalidBoard(InvalidCard):
    pass


class NotABoard(ValueError):
    pass


def is_kanban(page: Page) -> bool:
    return page_type(page) == KANBAN_TYPE


@dataclass(frozen=True)
class Card:
    title: str
    description: str = ""
    checklists: tuple[Checklist, ...] = ()
    comments: tuple[Comment, ...] = ()
    color: str = ""
    due: str = ""  # l'échéance : un jour « AAAA-MM-JJ », facultatif
    tags: tuple[str, ...] = ()  # des mots courts, un par étiquette ; sans doublon (la casse ne compte pas)

    def __post_init__(self) -> None:
        object.__setattr__(self, "title", one_line(self.title, "une carte", InvalidBoard))
        object.__setattr__(self, "description", clean_block(self.description))
        if self.color and self.color not in CANVAS_COLORS:
            raise InvalidBoard(f"couleur inconnue : {self.color} (au choix : {', '.join(CANVAS_COLORS)})")
        object.__setattr__(self, "tags", clean_tags(self.tags, InvalidBoard))
        if self.due and not is_day(self.due):
            raise InvalidBoard(f"échéance invalide : {self.due} (au format 2026-10-26)")


@dataclass(frozen=True)
class Column:
    title: str
    cards: tuple[Card, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "title", one_line(self.title, "une colonne", InvalidBoard))


@dataclass(frozen=True)
class Board:
    columns: tuple[Column, ...]


def new_board() -> Board:
    return Board(tuple(Column(title) for title in DEFAULT_COLUMNS))


# --- Commentaires signés par le wiki ---


def sign_comments(before: Board, after: Board, author: str, now: str) -> Board:
    """Le tableau à enregistrer : les commentaires déjà là restent tels quels, même sur une carte déplacée ; un
    nouveau commentaire est signé author et daté now, quoi qu'en dise qui enregistre ; l'auteur modifie (sa date
    reste) ou supprime les siens. ForeignComment si celui de quelqu'un d'autre change ou disparaît sans sa carte."""
    stored = [(comment, c.title) for column in before.columns for c in column.cards for comment in c.comments]
    board = Board(tuple(
        Column(column.title, tuple(
            replace(c, comments=tuple(sign_comment(stored, m, author, now) for m in c.comments))
            for c in column.cards
        ))
        for column in after.columns
    ))
    titles = {c.title for column in after.columns for c in column.cards}
    forbid_foreign_removals(stored, author, lambda title: title in titles)
    return board

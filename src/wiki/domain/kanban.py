"""Kanban : un type de page du wiki, comme Trello. Des colonnes de cartes ; une carte a un titre, une description
(Markdown), une ou plusieurs checklists, des commentaires (signés et datés) et une couleur facultative."""

from __future__ import annotations

from dataclasses import dataclass

from wiki.domain.model import CANVAS_COLORS, TYPE_PROPERTY, Page, PageType

KANBAN_TYPE = "kanban"
DEFAULT_COLUMNS = ("À faire", "En cours", "Fait")
PAGE_TYPE = PageType(KANBAN_TYPE, "un tableau Kanban")


class InvalidBoard(ValueError):
    pass


class NotABoard(ValueError):
    pass


def is_kanban(page: Page) -> bool:
    return any(p.name == TYPE_PROPERTY and p.value == KANBAN_TYPE for p in page.properties)


def _line(text: str, what: str) -> str:
    """Un titre : une ligne, sans espaces en trop, non vide."""
    line = " ".join(text.split())
    if not line:
        raise InvalidBoard(f"{what} doit avoir un titre")
    return line


def _block(text: str) -> str:
    """Du Markdown sur plusieurs lignes : sans espaces en fin de ligne ni lignes vides au début ou à la fin."""
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n")).strip("\n")


@dataclass(frozen=True)
class ChecklistItem:
    text: str
    done: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "text", _line(self.text, "un élément de checklist"))


@dataclass(frozen=True)
class Checklist:
    name: str
    items: tuple[ChecklistItem, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _line(self.name, "une checklist"))

    @property
    def progress(self) -> tuple[int, int]:
        """(éléments cochés, éléments)."""
        return sum(item.done for item in self.items), len(self.items)


@dataclass(frozen=True)
class Comment:
    author: str
    date: str  # « AAAA-MM-JJ HH:MM »
    text: str

    def __post_init__(self) -> None:
        text = _block(self.text)
        if not text:
            raise InvalidBoard("un commentaire doit avoir un texte")
        object.__setattr__(self, "text", text)
        object.__setattr__(self, "author", " ".join(self.author.split()))


@dataclass(frozen=True)
class Card:
    title: str
    description: str = ""
    checklists: tuple[Checklist, ...] = ()
    comments: tuple[Comment, ...] = ()
    color: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "title", _line(self.title, "une carte"))
        object.__setattr__(self, "description", _block(self.description))
        if self.color and self.color not in CANVAS_COLORS:
            raise InvalidBoard(f"couleur inconnue : {self.color} (au choix : {', '.join(CANVAS_COLORS)})")


@dataclass(frozen=True)
class Column:
    title: str
    cards: tuple[Card, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "title", _line(self.title, "une colonne"))


@dataclass(frozen=True)
class Board:
    columns: tuple[Column, ...]


def new_board() -> Board:
    return Board(tuple(Column(title) for title in DEFAULT_COLUMNS))


# --- Commentaires signés par le wiki ---


class ForeignComment(InvalidBoard):
    """Le commentaire de quelqu'un d'autre ne se modifie ni ne se supprime (sauf avec sa carte)."""


def sign_comments(before: Board, after: Board, author: str, now: str) -> Board:
    """Le tableau à enregistrer : les commentaires déjà là restent tels quels, même sur une carte déplacée ; un
    nouveau commentaire est signé author et daté now, quoi qu'en dise qui enregistre ; l'auteur modifie (sa date
    reste) ou supprime les siens. ForeignComment si celui de quelqu'un d'autre change ou disparaît sans sa carte."""
    remaining = [(comment, c.title) for column in before.columns for c in column.cards for comment in c.comments]

    def take(match) -> Comment | None:
        found = next((entry for entry in remaining if match(entry[0])), None)
        if found is None:
            return None
        remaining.remove(found)
        return found[0]

    def signed(comment: Comment) -> Comment:
        if take(lambda kept: kept == comment):
            return comment
        stored = take(lambda kept: (kept.author, kept.date) == (comment.author, comment.date))
        if stored is not None and stored.author != author:
            raise ForeignComment(f"le commentaire de {stored.author} ne se modifie pas")
        if stored is not None:
            return Comment(author, stored.date, comment.text)
        return Comment(author, now, comment.text)

    board = Board(tuple(
        Column(column.title, tuple(
            Card(c.title, c.description, c.checklists, tuple(signed(m) for m in c.comments), c.color)
            for c in column.cards
        ))
        for column in after.columns
    ))
    titles = {c.title for column in after.columns for c in column.cards}
    for comment, title in remaining:
        if comment.author != author and title in titles:
            raise ForeignComment(f"le commentaire de {comment.author} ne se supprime pas")
    return board

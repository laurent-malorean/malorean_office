"""Un Kanban en Markdown, lisible tel quel (et dans Obsidian). La page du tableau donne ses colonnes, dans l'ordre (propriété
« colonnes ») ; chaque carte est une page sous le tableau, ses champs en propriétés, son corps en texte :

    ---
    title: Préparer la démo
    type: kanban-carte
    colonne: En cours
    rang: 2
    couleur: rouge
    echeance: '2026-11-10'
    tags: Urgent, Site mobile
    ---
    La description, en Markdown.
    #### Checklist : Préparation
    - [x] Slides
    #### Commentaires
    - **laurent** · 2026-10-24 10:12 · Penser au micro

Un ancien tableau (sans propriété « colonnes ») était tout entier dans le texte de sa page ; il se lit encore, cartes comprises,
le temps d'être rangé en pages :

    ## À faire                                    ← une colonne
    ### Préparer la démo <!-- couleur: rouge -->  ← une carte (ses repères en commentaire)
    La description, puis ses checklists et ses commentaires.
"""

from __future__ import annotations

import re

from wiki.domain.card_body import split_card_text
from wiki.domain.days import is_day
from wiki.domain.kanban import (
    COLUMNS_PROPERTY, DEFAULT_COLUMNS, OPTIONAL_CARD_PROPERTIES, Board, Card, Column, card_from, card_properties, card_text,
)
from wiki.domain.model import CANVAS_COLORS
from wiki.infrastructure.markdown_fs.card_page_format import rewritten_page
from wiki.infrastructure.markdown_fs.front_matter import with_yaml_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header

_COLUMN = re.compile(r"^##[ \t]+(.+?)[ \t]*$")
_CARD = re.compile(r"^###[ \t]+(.+?)[ \t]*$")
_MARK = re.compile(r"\s*<!--\s*(couleur|échéance|tags)\s*:\s*([^>]*?)\s*-->\s*$")


def read_board(file: str) -> Board:
    """Les colonnes du tableau, sans cartes (elles ont leur page) ; un ancien tableau avec ses cartes ; sans colonne écrite, les
    trois colonnes d'un tableau neuf."""
    meta, body = split_front_matter(file)
    if COLUMNS_PROPERTY in meta:
        names = meta[COLUMNS_PROPERTY] or []
        return Board(tuple(Column(str(name)) for name in (names if isinstance(names, list) else [names])))
    legacy = legacy_board(body)
    return legacy if legacy.columns else Board(tuple(Column(name) for name in DEFAULT_COLUMNS))


def board_file(file: str, board: Board) -> str:
    """La page du tableau avec ses colonnes dans l'en-tête. Le texte d'un ancien tableau (ses colonnes et ses cartes, désormais
    rangées en pages) est retiré ; un autre texte est gardé."""
    header, body = split_header(file)
    meta, _ = split_front_matter(file)
    kept = "" if COLUMNS_PROPERTY not in meta and legacy_board(body).columns else body
    return with_yaml_property(header, COLUMNS_PROPERTY, [column.title for column in board.columns]) + kept


def read_card(file: str) -> Card:
    meta, body = split_front_matter(file)
    properties = {str(name): "" if value is None else str(value) for name, value in meta.items()}
    return card_from(properties, properties.get("title", ""), body)


def card_file(file: str, card: Card) -> str:
    """La page d'une carte : son titre et ses propriétés réécrits en place (les propriétés ajoutées à la main restent), son corps
    réécrit."""
    return rewritten_page(file, card.title, card_properties(card), OPTIONAL_CARD_PROPERTIES, card_text(card))


# --- L'ancien tableau, tout entier dans le texte de sa page ---


def legacy_board(body: str) -> Board:
    reader = _BoardReader()
    for line in body.split("\n"):
        reader.read(line)
    return reader.board()


def _split_heading(heading: str) -> tuple[str, dict[str, str]]:
    """Le titre d'une carte et ses repères au bout (« <!-- couleur: rouge --> <!-- échéance: 2026-11-10 --> »)."""
    marks: dict[str, str] = {}
    while match := _MARK.search(heading):
        marks.setdefault(match[1], match[2])
        heading = heading[: match.start()]
    return heading, marks


class _BoardReader:
    """Lit le texte d'un ancien tableau ligne par ligne : une colonne, une carte, puis ce qui est sous la carte."""

    def __init__(self) -> None:
        self._columns: list[dict] = []
        self._card: dict | None = None

    def read(self, line: str) -> None:
        if match := _COLUMN.match(line):
            self._columns.append({"title": match[1], "cards": []})
            self._card = None
        elif (match := _CARD.match(line)) and self._columns:
            self._new_card(match[1])
        elif self._card is not None:
            self._card["lines"].append(line)  # sa description, ses checklists, ses commentaires : lus ensemble (split_card_text)

    def _new_card(self, heading: str) -> None:
        title, marks = _split_heading(heading)
        self._card = {"title": title, "color": marks.get("couleur", "") if marks.get("couleur") in CANVAS_COLORS else "",
                      "due": marks.get("échéance", "") if is_day(marks.get("échéance", "")) else "",
                      "tags": tuple(t.strip() for t in marks.get("tags", "").split(",") if t.strip()),
                      "lines": []}
        self._columns[-1]["cards"].append(self._card)

    def board(self) -> Board:
        return Board(tuple(
            Column(column["title"], tuple(_card_of(c, column["title"], rank) for rank, c in enumerate(column["cards"], start=1)))
            for column in self._columns
        ))


def _card_of(raw: dict, column: str, rank: int) -> Card:
    description, checklists, comments = split_card_text(raw["lines"])
    return Card(raw["title"], description, checklists, comments, raw["color"], raw["due"], raw["tags"], column, rank)

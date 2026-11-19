"""Un Kanban en Markdown, dans un seul fichier lisible tel quel (et dans Obsidian) :

    ## À faire                                    ← une colonne
    ### Préparer la démo <!-- couleur: rouge -->  ← une carte (sa couleur en commentaire)
    La description, en Markdown.                 ← jusqu'à la première partie de la carte
    #### Checklist : Préparation                  ← une checklist (une carte peut en avoir plusieurs)
    - [x] Slides
    #### Commentaires
    - **laurent** · 2026-10-24 10:12 · Penser au micro   (les lignes suivantes d'un commentaire, en retrait)

Ce qui précède la première colonne est ignoré.
"""

from __future__ import annotations

import re

from wiki.domain.card_body import checklist_markdown, comments_markdown, split_card_text
from wiki.domain.kanban import Board, Card, Column
from wiki.domain.days import is_day
from wiki.domain.model import CANVAS_COLORS
from wiki.infrastructure.markdown_fs.markdown_parser import split_header

_COLUMN = re.compile(r"^##[ \t]+(.+?)[ \t]*$")
_CARD = re.compile(r"^###[ \t]+(.+?)[ \t]*$")
_MARK = re.compile(r"\s*<!--\s*(couleur|échéance|tags)\s*:\s*([^>]*?)\s*-->\s*$")


def _split_heading(heading: str) -> tuple[str, dict[str, str]]:
    """Le titre d'une carte et ses repères au bout (« <!-- couleur: rouge --> <!-- échéance: 2026-11-10 --> »)."""
    marks: dict[str, str] = {}
    while match := _MARK.search(heading):
        marks.setdefault(match[1], match[2])
        heading = heading[: match.start()]
    return heading, marks


def read_board(file: str) -> Board:
    _, body = split_header(file)
    reader = _BoardReader()
    for line in body.split("\n"):
        reader.read(line)
    return reader.board()


class _BoardReader:
    """Lit le corps d'un Kanban ligne par ligne : une colonne, une carte, puis ce qui est sous la carte."""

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
            Column(column["title"], tuple(_card_of(c) for c in column["cards"]))
            for column in self._columns
        ))


def _card_of(raw: dict) -> Card:
    description, checklists, comments = split_card_text(raw["lines"])
    return Card(raw["title"], description, checklists, comments, raw["color"], raw["due"], raw["tags"])


def board_file(file: str, board: Board) -> str:
    """Le fichier du Kanban, mis à jour : l'en-tête reste, le corps est réécrit."""
    header, _ = split_header(file)
    columns = ["\n\n".join([f"## {column.title}", *map(_card, column.cards)]) for column in board.columns]
    return header + ("\n\n".join(columns) + "\n" if columns else "")


def _card(card: Card) -> str:
    head = f"### {card.title}" + (f" <!-- couleur: {card.color} -->" if card.color else "") + (f" <!-- échéance: {card.due} -->" if card.due else "") + (f" <!-- tags: {', '.join(card.tags)} -->" if card.tags else "")
    parts = [head + (f"\n{card.description}" if card.description else "")]
    parts += [checklist_markdown(checklist) for checklist in card.checklists]
    if card.comments:
        parts.append(comments_markdown(card.comments))
    return "\n\n".join(parts)

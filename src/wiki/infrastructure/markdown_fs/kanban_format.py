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

from wiki.domain.kanban import Board, Card, Checklist, ChecklistItem, Column, Comment
from wiki.domain.model import CANVAS_COLORS
from wiki.infrastructure.markdown_fs.markdown_parser import split_header

_COLUMN = re.compile(r"^##[ \t]+(.+?)[ \t]*$")
_CARD = re.compile(r"^###[ \t]+(.+?)[ \t]*$")
_CHECKLIST = re.compile(r"^####[ \t]+Checklist[ \t]*:[ \t]*(.+?)[ \t]*$", re.IGNORECASE)
_COMMENTS = re.compile(r"^####[ \t]+Commentaires[ \t]*$", re.IGNORECASE)
_ITEM = re.compile(r"^[ \t]*[-*+][ \t]+\[([ xX])\][ \t]+(.+?)[ \t]*$")
_COMMENT = re.compile(r"^[-*+][ \t]+\*\*(.+?)\*\*[ \t]*·[ \t]*([^·]+?)[ \t]*·[ \t]?(.*)$")
_COLOR = re.compile(r"\s*<!--\s*couleur\s*:\s*([^\s>]*)\s*-->\s*$")
_INDENT = "  "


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
        self._section = None  # « description », une checklist (dict), ou « comments »

    def read(self, line: str) -> None:
        if match := _COLUMN.match(line):
            self._columns.append({"title": match[1], "cards": []})
            self._card, self._section = None, None
        elif (match := _CARD.match(line)) and self._columns:
            self._new_card(match[1])
        elif self._card is not None:
            self._read_in_card(self._card, line)

    def _new_card(self, heading: str) -> None:
        color = _COLOR.search(heading)
        title = heading[: color.start()] if color else heading
        self._card = {"title": title, "color": color[1] if color and color[1] in CANVAS_COLORS else "",
                      "description": [], "checklists": [], "comments": []}
        self._columns[-1]["cards"].append(self._card)
        self._section = "description"

    def _read_in_card(self, card: dict, line: str) -> None:
        if match := _CHECKLIST.match(line):
            self._section = {"name": match[1], "items": []}
            card["checklists"].append(self._section)
        elif _COMMENTS.match(line):
            self._section = "comments"
        elif self._section == "description":
            card["description"].append(line)
        elif isinstance(self._section, dict) and (match := _ITEM.match(line)):
            self._section["items"].append(ChecklistItem(match[2], match[1] != " "))
        elif self._section == "comments":
            self._read_comment(card, line)

    @staticmethod
    def _read_comment(card: dict, line: str) -> None:
        if match := _COMMENT.match(line):
            card["comments"].append([match[1], match[2], [match[3]]])
        elif line.startswith(_INDENT) and card["comments"]:
            card["comments"][-1][2].append(line[len(_INDENT):])

    def board(self) -> Board:
        return Board(tuple(
            Column(column["title"], tuple(
                Card(
                    c["title"],
                    "\n".join(c["description"]),
                    tuple(Checklist(k["name"], tuple(k["items"])) for k in c["checklists"]),
                    tuple(Comment(author, date, "\n".join(text)) for author, date, text in c["comments"]),
                    c["color"],
                )
                for c in column["cards"]
            ))
            for column in self._columns
        ))


def board_file(file: str, board: Board) -> str:
    """Le fichier du Kanban, mis à jour : l'en-tête reste, le corps est réécrit."""
    header, _ = split_header(file)
    columns = ["\n\n".join([f"## {column.title}", *map(_card, column.cards)]) for column in board.columns]
    return header + ("\n\n".join(columns) + "\n" if columns else "")


def _card(card: Card) -> str:
    head = f"### {card.title}" + (f" <!-- couleur: {card.color} -->" if card.color else "")
    parts = [head + (f"\n{card.description}" if card.description else "")]
    for checklist in card.checklists:
        items = "".join(f"\n- [{'x' if item.done else ' '}] {item.text}" for item in checklist.items)
        parts.append(f"#### Checklist : {checklist.name}{items}")
    if card.comments:
        lines = []
        for comment in card.comments:
            first, *rest = comment.text.split("\n")
            lines.append(f"- **{comment.author}** · {comment.date} · {first}")
            lines += [f"{_INDENT}{line}" for line in rest]
        parts.append("#### Commentaires\n" + "\n".join(lines))
    return "\n\n".join(parts)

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
    columns: list[dict] = []
    card: dict | None = None
    section = None  # « description », une checklist (dict), ou « comments »
    for line in body.split("\n"):
        if match := _COLUMN.match(line):
            columns.append({"title": match[1], "cards": []})
            card, section = None, None
        elif (match := _CARD.match(line)) and columns:
            color = _COLOR.search(match[1])
            title = match[1][: color.start()] if color else match[1]
            card = {"title": title, "color": color[1] if color and color[1] in CANVAS_COLORS else "",
                    "description": [], "checklists": [], "comments": []}
            columns[-1]["cards"].append(card)
            section = "description"
        elif card is None:
            continue
        elif match := _CHECKLIST.match(line):
            section = {"name": match[1], "items": []}
            card["checklists"].append(section)
        elif _COMMENTS.match(line):
            section = "comments"
        elif section == "description":
            card["description"].append(line)
        elif isinstance(section, dict) and (match := _ITEM.match(line)):
            section["items"].append(ChecklistItem(match[2], match[1] != " "))
        elif section == "comments":
            if match := _COMMENT.match(line):
                card["comments"].append([match[1], match[2], [match[3]]])
            elif line.startswith(_INDENT) and card["comments"]:
                card["comments"][-1][2].append(line[len(_INDENT):])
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
        for column in columns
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

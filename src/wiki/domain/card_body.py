"""Le corps d'une carte : ce qu'une action du CRM écrit dans sa page. Le texte : la
description, puis les checklists (une ou plusieurs), puis les commentaires (datés, sans auteur) ; et en propriétés,
les tags (une liste) et le rang (la place choisie dans la colonne)."""

from __future__ import annotations

import re
from dataclasses import dataclass


class InvalidCard(ValueError):
    pass


def one_line(text: str, what: str, error: type[ValueError] = InvalidCard) -> str:
    """Un titre : une ligne, sans espaces en trop, non vide ; sinon error."""
    line = " ".join(text.split())
    if not line:
        raise error(f"{what} doit avoir un titre")
    return line


def clean_block(text: str) -> str:
    """Du Markdown sur plusieurs lignes : sans espaces en fin de ligne ni lignes vides au début ou à la fin."""
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n")).strip("\n")


@dataclass(frozen=True)
class ChecklistItem:
    text: str
    done: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "text", one_line(self.text, "un élément de checklist"))


@dataclass(frozen=True)
class Checklist:
    name: str
    items: tuple[ChecklistItem, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", one_line(self.name, "une checklist"))

    @property
    def progress(self) -> tuple[int, int]:
        """(éléments cochés, éléments)."""
        return sum(item.done for item in self.items), len(self.items)


@dataclass(frozen=True)
class Comment:
    """Un texte daté ajouté à une action : sans auteur (une seule personne l'écrit, format commun)."""

    date: str  # « AAAA-MM-JJ HH:MM »
    text: str

    def __post_init__(self) -> None:
        text = clean_block(self.text)
        if not text:
            raise InvalidCard("un commentaire doit avoir un texte")
        if not _DAY_TIME.match(self.date):
            raise InvalidCard(f"date de commentaire invalide : {self.date} (au format 2026-10-26 09:30)")
        object.__setattr__(self, "text", text)


def clean_tags(tags: tuple[str, ...], error: type[ValueError] = InvalidCard) -> tuple[str, ...]:
    """Les tags d'une carte ou d'une action : une ligne chacun, sans doublon (la casse ne compte pas), sans « , < > » (la
    virgule les sépare dans le fichier, les chevrons ferment le commentaire d'une carte) ; sinon error."""
    kept: dict[str, str] = {}
    for tag in tags:
        name = " ".join(tag.split())
        if any(char in name for char in ",<>"):
            raise error(f"tag refusé : {name} (ni virgule ni chevron)")
        if name:
            kept.setdefault(name.casefold(), name)
    return tuple(kept.values())


# --- Le texte de la page : description, checklists, commentaires ---

_CHECKLIST_HEAD = re.compile(r"^####[ \t]+(?:Liste à cocher|Checklist)[ \t]*:[ \t]*(.+?)[ \t]*$", re.IGNORECASE)  # « Checklist » : l'écriture d'avant
_CHECKLIST_ITEM = re.compile(r"^[ \t]*[-*+][ \t]+\[([ xX])\][ \t]+(.+?)[ \t]*$")
_COMMENTS_HEAD = re.compile(r"^####[ \t]+Commentaires[ \t]*$", re.IGNORECASE)
_DAY_TIME = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
_COMMENT_START = re.compile(r"^[-*+][ \t]+(\d{4}-\d{2}-\d{2} \d{2}:\d{2})[ \t]*·[ \t]?(.*)$")
_OLD_COMMENT_START = re.compile(r"^[-*+][ \t]+\*\*(.+?)\*\*[ \t]*·[ \t]*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})[ \t]*·[ \t]?(.*)$")  # l'écriture d'avant, avec auteur
_INDENT = "  "


def checklist_name(line: str) -> str | None:
    """Le nom d'une checklist si la ligne est son titre (« #### Liste à cocher : nom »)."""
    match = _CHECKLIST_HEAD.match(line)
    return match[1] if match else None


def checklist_item(line: str) -> ChecklistItem | None:
    """L'élément à cocher d'une ligne (« - [x] texte »), None si ce n'en est pas un."""
    match = _CHECKLIST_ITEM.match(line)
    return ChecklistItem(match[2], match[1] != " ") if match else None


def is_comments_head(line: str) -> bool:
    return bool(_COMMENTS_HEAD.match(line))


def comments_from(lines: list[str]) -> tuple[Comment, ...]:
    """Les commentaires sous « #### Commentaires » : « - date · texte », les lignes suivantes d'un commentaire en retrait
    (celle d'avant, « - **auteur** · date · texte », se lit aussi : l'auteur est ignoré). Un commentaire sans texte est ignoré."""
    found: list[list] = []
    for line in lines:
        if match := _COMMENT_START.match(line):
            found.append([match[1], [match[2]]])
        elif match := _OLD_COMMENT_START.match(line):
            found.append([match[2], [match[3]]])
        elif line.startswith(_INDENT) and found:
            found[-1][1].append(line[len(_INDENT):])
    return tuple(Comment(date, "\n".join(text)) for date, text in found if "".join(text).strip())


def split_card_text(lines: list[str]) -> tuple[str, tuple[Checklist, ...], tuple[Comment, ...]]:
    """Le texte d'une carte ou d'une action : sa description (jusqu'au premier titre « #### »), ses checklists et ses
    commentaires, dans l'ordre où ils sont écrits (une checklist peut suivre les commentaires)."""
    description: list[str] = []
    checklists: list[tuple[str, list[ChecklistItem]]] = []
    comment_lines: list[str] = []
    section = description  # la partie où vont les lignes : description, une liste d'éléments, ou commentaires
    for line in lines:
        if (name := checklist_name(line)) is not None:
            section = []
            checklists.append((name, section))
        elif is_comments_head(line):
            section = comment_lines
        elif section is description or section is comment_lines:
            section.append(line)
        elif (item := checklist_item(line)) is not None:
            section.append(item)
    return "\n".join(description), tuple(Checklist(n, tuple(items)) for n, items in checklists), comments_from(comment_lines)


def checklist_markdown(checklist: Checklist) -> str:
    items = "".join(f"\n- [{'x' if item.done else ' '}] {item.text}" for item in checklist.items)
    return f"#### Liste à cocher : {checklist.name}{items}"


def comments_markdown(comments: tuple[Comment, ...]) -> str:
    """Le bloc « #### Commentaires » ; vide sans commentaire."""
    lines = []
    for comment in comments:
        first, *rest = comment.text.split("\n")
        lines.append(f"- {comment.date} · {first}")
        lines += [f"{_INDENT}{line}" for line in rest]
    return "#### Commentaires\n" + "\n".join(lines) if comments else ""


def card_body(description: str, checklists: tuple[Checklist, ...], comments: tuple[Comment, ...]) -> str:
    """Le texte de la page d'une carte ou d'une action : sa description, puis ses checklists, puis ses commentaires."""
    lists = [checklist_markdown(c) for c in checklists]
    return "\n\n".join(part for part in (description, *lists, comments_markdown(comments)) if part)


def split_card_body(body: str) -> tuple[str, tuple[Checklist, ...], tuple[Comment, ...]]:
    """Le texte d'une page de carte ou d'action : sa description, ses checklists et ses commentaires."""
    description, checklists, comments = split_card_text(body.split("\n"))
    return description.rstrip(), checklists, comments


# --- Les propriétés : tags et rang ---


def tags_from(value: str | list | tuple | None) -> tuple[str, ...]:
    """Les tags écrits dans la page : une liste (l'écriture actuelle) ou un texte séparé par des virgules (celle d'avant)."""
    if value is None:
        return ()
    items = value.split(",") if isinstance(value, str) else [str(item) for item in value]
    return tuple(item.strip() for item in items if item.strip())


def rank_value(rank: int | None) -> str:
    return "" if rank is None else str(rank)


def rank_from(value: str) -> int | None:
    """Le rang écrit dans la page ; None s'il n'y en a pas (ou s'il a été écrit à la main autrement qu'en nombre)."""
    return int(value) if value.strip().isdigit() else None

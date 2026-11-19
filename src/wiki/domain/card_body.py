"""Le corps d'une carte : ce qu'une carte de Kanban et une action du CRM écrivent pareil dans leur page. Le texte : la
description, puis les checklists (une ou plusieurs), puis les commentaires (signés et datés par le wiki) ; et en propriétés,
les tags (séparés par des virgules) et le rang (la place choisie dans la colonne)."""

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
    author: str
    date: str  # « AAAA-MM-JJ HH:MM »
    text: str

    def __post_init__(self) -> None:
        text = clean_block(self.text)
        if not text:
            raise InvalidCard("un commentaire doit avoir un texte")
        object.__setattr__(self, "text", text)
        object.__setattr__(self, "author", " ".join(self.author.split()))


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


class ForeignComment(InvalidCard):
    """Le commentaire de quelqu'un d'autre ne se modifie ni ne se supprime (sauf avec sa carte)."""


def sign_comment(stored: list[tuple[Comment, str]], comment: Comment, author: str, now: str) -> Comment:
    """Le commentaire à enregistrer, rapproché de ceux déjà enregistrés (stored : le commentaire et ce qui le porte, le titre
    de sa carte ; celui qu'on retrouve en est retiré). Inchangé : gardé tel quel. Neuf : signé author et daté now, quoi qu'en
    dise qui enregistre. Modifié par son auteur : sa date reste. ForeignComment si c'est celui de quelqu'un d'autre."""
    def take(match) -> Comment | None:
        found = next((entry for entry in stored if match(entry[0])), None)
        if found is None:
            return None
        stored.remove(found)
        return found[0]

    if take(lambda kept: kept == comment):
        return comment
    kept = take(lambda other: (other.author, other.date) == (comment.author, comment.date))
    if kept is None:
        return Comment(author, now, comment.text)
    if kept.author != author:
        raise ForeignComment(f"le commentaire de {kept.author} ne se modifie pas")
    return Comment(author, kept.date, comment.text)


def forbid_foreign_removals(stored: list[tuple[Comment, str]], author: str, still_there=lambda owner: True) -> None:
    """Ce qu'il reste de stored n'a pas été retrouvé : ces commentaires disparaissent. ForeignComment si l'un est celui de
    quelqu'un d'autre, sauf si ce qui le porte a disparu avec lui (still_there(porteur) faux : une carte supprimée)."""
    for comment, owner in stored:
        if comment.author != author and still_there(owner):
            raise ForeignComment(f"le commentaire de {comment.author} ne se supprime pas")


def sign_page_comments(before: tuple[Comment, ...], after: tuple[Comment, ...], author: str, now: str) -> tuple[Comment, ...]:
    """Les commentaires d'une carte ou d'une action à enregistrer : ceux déjà là restent tels quels ; un nouveau est signé
    author et daté now, quoi qu'en dise qui enregistre ; l'auteur modifie (sa date reste) ou supprime les siens.
    ForeignComment si celui de quelqu'un d'autre change ou disparaît."""
    stored = [(comment, "") for comment in before]
    signed = tuple(sign_comment(stored, comment, author, now) for comment in after)
    forbid_foreign_removals(stored, author)
    return signed


# --- Le texte de la page : description, checklists, commentaires ---

_CHECKLIST_HEAD = re.compile(r"^####[ \t]+Checklist[ \t]*:[ \t]*(.+?)[ \t]*$", re.IGNORECASE)
_CHECKLIST_ITEM = re.compile(r"^[ \t]*[-*+][ \t]+\[([ xX])\][ \t]+(.+?)[ \t]*$")
_COMMENTS_HEAD = re.compile(r"^####[ \t]+Commentaires[ \t]*$", re.IGNORECASE)
_COMMENT_START = re.compile(r"^[-*+][ \t]+\*\*(.+?)\*\*[ \t]*·[ \t]*([^·]+?)[ \t]*·[ \t]?(.*)$")
_INDENT = "  "


def checklist_name(line: str) -> str | None:
    """Le nom d'une checklist si la ligne est son titre (« #### Checklist : nom »)."""
    match = _CHECKLIST_HEAD.match(line)
    return match[1] if match else None


def checklist_item(line: str) -> ChecklistItem | None:
    """L'élément à cocher d'une ligne (« - [x] texte »), None si ce n'en est pas un."""
    match = _CHECKLIST_ITEM.match(line)
    return ChecklistItem(match[2], match[1] != " ") if match else None


def is_comments_head(line: str) -> bool:
    return bool(_COMMENTS_HEAD.match(line))


def comments_from(lines: list[str]) -> tuple[Comment, ...]:
    """Les commentaires sous « #### Commentaires » : « - **auteur** · date · texte », les lignes suivantes d'un
    commentaire en retrait. Un commentaire sans texte est ignoré."""
    found: list[list] = []
    for line in lines:
        if match := _COMMENT_START.match(line):
            found.append([match[1], match[2], [match[3]]])
        elif line.startswith(_INDENT) and found:
            found[-1][2].append(line[len(_INDENT):])
    return tuple(Comment(author, date, "\n".join(text)) for author, date, text in found if "".join(text).strip())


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
    return f"#### Checklist : {checklist.name}{items}"


def comments_markdown(comments: tuple[Comment, ...]) -> str:
    """Le bloc « #### Commentaires » ; vide sans commentaire."""
    lines = []
    for comment in comments:
        first, *rest = comment.text.split("\n")
        lines.append(f"- **{comment.author}** · {comment.date} · {first}")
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


def tags_value(tags: tuple[str, ...]) -> str:
    return ", ".join(tags)


def tags_from(value: str) -> tuple[str, ...]:
    return tuple(tag.strip() for tag in value.split(",") if tag.strip())


def rank_value(rank: int | None) -> str:
    return "" if rank is None else str(rank)


def rank_from(value: str) -> int | None:
    """Le rang écrit dans la page ; None s'il n'y en a pas (ou s'il a été écrit à la main autrement qu'en nombre)."""
    return int(value) if value.strip().isdigit() else None

"""Liens Obsidian (« [[Nom]] », « [[Nom|texte]] », « [[Nom#Section]] », « ![[fichier]] ») : les lire dans le
Markdown. Ce qu'ils désignent : domain/obsidian_links.py ; les récrire après un déplacement : page_links.py."""

from __future__ import annotations

import re

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline

OBSIDIAN_LINK = re.compile(
    r"(?P<embed>!?)\[\[(?P<name>[^\[\]|#^\n]+)(?P<section>[#^][^\[\]|\n]*)?(?:\|(?P<label>[^\[\]\n]*))?\]\]"
)
TOKEN = "obsidian_link"


def obsidian_links(md: MarkdownIt) -> None:
    """Ajoute la lecture des liens Obsidian : un élément « obsidian_link » (meta : name, embed, label). Le code dans la
    ligne est lu avant : un lien Obsidian n'y est pas reconnu."""
    md.inline.ruler.before("link", TOKEN, _read_link)


def _read_link(state: StateInline, silent: bool) -> bool:
    match = OBSIDIAN_LINK.match(state.src, state.pos, state.posMax)
    if not match or not match["name"].strip():
        return False
    if not silent:
        token = state.push(TOKEN, "", 0)
        token.meta = {"name": match["name"].strip(), "embed": bool(match["embed"]), "label": label(match)}
        token.content = match.group()
    state.pos = match.end()
    return True


def label(match: re.Match[str]) -> str:
    """Le texte affiché : celui après la barre verticale ; sinon le nom, suivi de sa section (« Nom > Section »).
    Un fichier inclus montre son nom : le nombre après sa barre verticale est sa taille, pas un texte."""
    name, section, text = match["name"].strip(), (match["section"] or "").lstrip("#^").strip(), match["label"]
    if text is not None and text.strip() and not (match["embed"] and text.strip().isdigit()):
        return text.strip()
    return f"{name} > {section}" if section and not match["embed"] else name


def has_obsidian_links(markdown: str) -> bool:
    return "[[" in markdown and OBSIDIAN_LINK.search(markdown) is not None


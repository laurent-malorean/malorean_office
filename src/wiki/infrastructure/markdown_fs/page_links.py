"""Liens entre pages : chemins Markdown relatifs ↔ identifiants de page.

Un lien est écrit relativement au dossier du fichier qui le contient,
comme dans tout éditeur Markdown : depuis accueil/architecture.md,
« architecture/api.md » désigne l'enfant, « glossaire.md » la sœur.
"""

from __future__ import annotations

import re
from urllib.parse import quote, unquote

from markdown_it import MarkdownIt

from wiki.domain.model import InvalidPageId, PageId, PageLink

_EXTENSION = ".md"


def resolve_page_href(source: PageId, href: str) -> PageLink | None:
    path = unquote(href.split("#", 1)[0].split("?", 1)[0])
    if not path.endswith(_EXTENSION):
        return None
    segments = [] if path.startswith("/") else list(source.segments[:-1])
    for part in path.removesuffix(_EXTENSION).split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not segments:
                return None
            segments.pop()
        else:
            segments.append(part)
    try:
        return PageLink(PageId(tuple(segments)))
    except InvalidPageId:
        return None


def page_href(source: PageId, target: PageId) -> str:
    base, target_dir = source.segments[:-1], target.segments[:-1]
    common = 0
    while common < min(len(base), len(target_dir)) and base[common] == target_dir[common]:
        common += 1
    return _href([".."] * (len(base) - common) + list(target_dir[common:]) + [target.segments[-1]])


def _href(parts: list[str]) -> str:
    """Chemin de lien vers un fichier de page, encodé pour le Markdown."""
    return quote("/".join(parts) + _EXTENSION, safe="/")


# « [texte](lien) » et définition « [1]: lien » ; le lien est le groupe « href ».
_INLINE_HREF = re.compile(r"(?<=\]\()(?P<href>[^)\s]+)")
_DEFINITION_HREF = re.compile(r"^(?P<lead> {0,3}\[[^\]]+\]:[ \t]*)(?P<href>\S+)")
_BACKTICKS = re.compile(r"`+")
_md = MarkdownIt("commonmark")
_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def rebase_links(markdown: str, old: PageId, new: PageId, moved: tuple[PageId, PageId]) -> str:
    """Récrit les liens d'une page déplacée de old à new pour qu'ils désignent toujours les mêmes pages.
    moved : (ancienne, nouvelle) racine des pages déplacées avec elle, dont les liens suivent le déplacement.
    Le code (blocs et `…` dans la ligne) n'est pas touché ; un lien encore juste depuis new garde son écriture."""

    def target(page: PageId) -> PageId:
        old_root, new_root = moved
        if page.segments[: len(old_root.segments)] == old_root.segments:
            return PageId(new_root.segments + page.segments[len(old_root.segments) :])
        return page

    def rebase(href: str) -> str:
        link = None if _SCHEME.match(href) else resolve_page_href(old, href)
        if link is None:
            return href
        wanted = target(link.target)
        current = resolve_page_href(new, href)
        if current is not None and current.target == wanted:
            return href
        fragment = href[len(href.split("#", 1)[0]) :]
        if href.startswith("/"):  # lien depuis la racine du workspace : il le reste
            return _href(["", *wanted.segments]) + fragment
        return page_href(new, wanted) + fragment

    def rebase_text(text: str) -> str:
        return _INLINE_HREF.sub(lambda m: rebase(m["href"]), text)

    def rebase_line(line: str) -> str:
        """Hors du code dans la ligne (`…`)."""
        parts, start = [], 0
        for begin, end in _code_spans(line):
            parts += [rebase_text(line[start:begin]), line[begin:end]]
            start = end
        parts.append(rebase_text(line[start:]))
        return _DEFINITION_HREF.sub(lambda m: m["lead"] + rebase(m["href"]), "".join(parts))

    # Lignes des blocs de code (délimités ou indentés), repérées comme le fait l'affichage.
    code = {
        n
        for token in _md.parse(markdown)
        if token.type in ("fence", "code_block") and token.map
        for n in range(*token.map)
    }
    lines = markdown.split("\n")
    return "\n".join(line if n in code else rebase_line(line) for n, line in enumerate(lines))


def _code_spans(line: str) -> list[tuple[int, int]]:
    """Le code dans la ligne, selon CommonMark : une suite d'accents graves ouvre du code seulement si une suite
    de même longueur la ferme plus loin ; un accent grave précédé de « \\ » est un simple caractère."""
    spans = []
    i = 0
    while i < len(line):
        if line[i] == "\\":
            i += 2
            continue
        if line[i] != "`":
            i += 1
            continue
        opened = len(line) - len(line[i:].lstrip("`"))  # fin de la suite d'accents graves
        closing = next((m for m in _BACKTICKS.finditer(line, opened) if len(m.group()) == opened - i), None)
        if closing is None:
            i = opened  # sans fermeture : de simples caractères
        else:
            spans.append((i, closing.end()))
            i = closing.end()
    return spans

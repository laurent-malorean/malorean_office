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
    parts = [".."] * (len(base) - common) + list(target_dir[common:]) + [target.segments[-1]]
    return quote("/".join(parts) + _EXTENSION, safe="/")


# « [texte](lien) » et définition « [1]: lien » ; le lien est le groupe « href ».
_INLINE_HREF = re.compile(r"(?<=\]\()(?P<href>[^)\s]+)")
_DEFINITION_HREF = re.compile(r"^(?P<lead> {0,3}\[[^\]]+\]:[ \t]*)(?P<href>\S+)")
_CODE_SPAN = re.compile(r"(`+).*?(?<!`)\1(?!`)")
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
            return quote("/" + "/".join(wanted.segments) + _EXTENSION, safe="/") + fragment
        return page_href(new, wanted) + fragment

    def rebase_text(text: str) -> str:
        return _INLINE_HREF.sub(lambda m: rebase(m["href"]), text)

    def rebase_line(line: str) -> str:
        """Hors du code dans la ligne (`…`)."""
        parts, start = [], 0
        for span in _CODE_SPAN.finditer(line):
            parts += [rebase_text(line[start : span.start()]), span.group()]
            start = span.end()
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

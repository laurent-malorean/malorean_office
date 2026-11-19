"""Liens entre pages : chemins Markdown relatifs ↔ identifiants de page.

Un lien est écrit relativement au dossier du fichier qui le contient,
comme dans tout éditeur Markdown : depuis accueil/architecture.md,
« architecture/api.md » désigne l'enfant, « glossaire.md » la sœur.
"""

from __future__ import annotations

import re
from urllib.parse import quote, unquote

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
_FENCE = re.compile(r"^ {0,3}(```|~~~)")
_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def rebase_links(markdown: str, old: PageId, new: PageId, moved: tuple[PageId, PageId]) -> str:
    """Récrit les liens d'une page déplacée de old à new pour qu'ils désignent toujours les mêmes pages.
    moved : (ancienne, nouvelle) racine des pages déplacées avec elle, dont les liens suivent le déplacement.
    Les blocs de code ne sont pas touchés ; un lien encore juste depuis new garde son écriture."""

    def target(page: PageId) -> PageId:
        old_root, new_root = moved
        if page.segments[: len(old_root.segments)] == old_root.segments:
            return PageId(new_root.segments + page.segments[len(old_root.segments) :])
        return page

    def rebase(href: str) -> str:
        external = href.startswith("/") or _SCHEME.match(href)
        link = None if external else resolve_page_href(old, href)
        if link is None:
            return href
        wanted = target(link.target)
        current = resolve_page_href(new, href)
        if current is not None and current.target == wanted:
            return href
        fragment = href[len(href.split("#", 1)[0]) :]
        return page_href(new, wanted) + fragment

    lines = markdown.split("\n")
    in_code = False
    for n, line in enumerate(lines):
        if _FENCE.match(line):
            in_code = not in_code
            continue
        if in_code:
            continue
        line = _INLINE_HREF.sub(lambda m: rebase(m["href"]), line)
        lines[n] = _DEFINITION_HREF.sub(lambda m: m["lead"] + rebase(m["href"]), line)
    return "\n".join(lines)

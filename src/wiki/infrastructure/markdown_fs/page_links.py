"""Liens entre pages : chemins Markdown relatifs ↔ identifiants de page.

Un lien est écrit relativement au dossier du fichier qui le contient,
comme dans tout éditeur Markdown : depuis accueil/architecture.md,
« architecture/api.md » désigne l'enfant, « glossaire.md » la sœur.
"""

from __future__ import annotations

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

"""Liens entre pages : chemins Markdown relatifs ↔ identifiants de page.

Un lien est écrit relativement au dossier du fichier qui le contient,
comme dans tout éditeur Markdown : depuis accueil/architecture.md,
« architecture/api.md » désigne l'enfant, « glossaire.md » la sœur.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from urllib.parse import quote, unquote

from markdown_it import MarkdownIt

from wiki.application.ports import LinkFix
from wiki.domain.model import FileLink, InvalidPageId, PageId, PageLink
from wiki.infrastructure.markdown_fs.obsidian_links import OBSIDIAN_LINK

_EXTENSION = ".md"


def resolve_page_href(source: PageId, href: str) -> PageLink | None:
    link = resolve_href(source, href)
    return link if isinstance(link, PageLink) else None


def resolve_href(source: PageId, href: str) -> PageLink | FileLink | None:
    """Une page (chemin en « .md ») ou un fichier joint (tout autre chemin vers un fichier) ; None sinon."""
    path = unquote(href.split("#", 1)[0].split("?", 1)[0])
    is_page = path.endswith(_EXTENSION)
    if not path or path.endswith("/"):
        return None
    segments = _walk(source, path.removesuffix(_EXTENSION) if is_page else path)
    if not segments:
        return None
    if not is_page:
        return None if any(part.startswith(".") for part in segments) else FileLink("/".join(segments))
    try:
        return PageLink(PageId(tuple(segments)))
    except InvalidPageId:
        return None


def _walk(source: PageId, path: str) -> list[str] | None:
    """Les dossiers et le nom désignés par un chemin relatif au dossier de source (ou absolu dans le workspace)."""
    segments = [] if path.startswith("/") else list(source.segments[:-1])
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not segments:
                return None
            segments.pop()
        else:
            segments.append(part)
    return segments


def page_href(source: PageId, target: PageId) -> str:
    base, target_dir = source.segments[:-1], target.segments[:-1]
    common = 0
    while common < min(len(base), len(target_dir)) and base[common] == target_dir[common]:
        common += 1
    return _href([".."] * (len(base) - common) + list(target_dir[common:]) + [target.segments[-1]])


def file_href(source: PageId, path: str) -> str:
    """Chemin de lien vers un fichier joint (chemin depuis la racine du workspace), relatif à la page source."""
    base, target = list(source.segments[:-1]), path.split("/")
    common = 0
    while common < min(len(base), len(target) - 1) and base[common] == target[common]:
        common += 1
    return quote("/".join([".."] * (len(base) - common) + target[common:]), safe="/")


def _href(parts: list[str]) -> str:
    """Chemin de lien vers un fichier de page, encodé pour le Markdown."""
    return quote("/".join(parts) + _EXTENSION, safe="/")


# « [texte](lien) » et définition « [1]: lien », même dans une citation ; le lien est le groupe « href » :
# entre chevrons (« <ma page.md> »), ou sans espace, avec éventuellement des parenthèses équilibrées.
_HREF = r"<[^<>\n]*>|(?:[^\s()\\]|\\.|\((?:[^\s()\\]|\\.)*\))+"
_INLINE_HREF = re.compile(rf"(?<=\]\()[ \t]*(?P<href>{_HREF})")
_DEFINITION_HREF = re.compile(rf"^(?:[ \t]*>)*[ \t]{{0,3}}\[[^\]]+\]:[ \t]*(?P<href>{_HREF})", re.MULTILINE)
_BACKTICKS = re.compile(r"`+")
_md = MarkdownIt("commonmark")
_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def rebase_links(markdown: str, old: PageId, new: PageId, moved: tuple[PageId, PageId]) -> str:
    """Récrit les liens d'une page déplacée de old à new pour qu'ils désignent toujours les mêmes pages.
    moved : (ancienne, nouvelle) racine des pages déplacées avec elle, dont les liens suivent le déplacement.
    Le code (blocs et `…` dans la ligne) n'est pas touché ; un lien encore juste depuis new garde son écriture.
    Un lien Obsidian écrit avec le chemin complet d'une page déplacée est récrit ; un lien Obsidian par nom ne change pas."""
    rebased = _map_hrefs(markdown, lambda href: _rebased_href(href, old, new, moved))
    return _map_obsidian_names(rebased, lambda name: _moved_name(name, moved))


def _moved_name(name: str, moved: tuple[PageId, PageId]) -> str | None:
    """Le chemin complet (depuis la racine du workspace) d'une page déplacée, ou d'un fichier rangé avec elle, une fois
    déplacée ; None pour un nom seul ou un chemin qui ne la concerne pas."""
    old_root, new_root = moved
    parts = name.split("/")
    stem = [*parts[:-1], parts[-1].removesuffix(_EXTENSION)]
    size = len(old_root.segments)
    if len(parts) < 2 or [part.casefold() for part in stem[:size]] != [segment.casefold() for segment in old_root.segments]:
        return None
    extension = parts[-1][len(stem[-1]) :] if len(parts) == size else ""  # « .md » écrit après la page déplacée
    return "/".join([*new_root.segments, *parts[size:]]) + extension


def _map_obsidian_names(markdown: str, change: Callable[[str], str | None]) -> str:
    """Remplace le nom de chaque lien Obsidian que change remplace (None : gardé), sauf dans le code."""

    def change_paragraph(text: str) -> str:
        spans = _code_spans(text)

        def replace(match: re.Match[str]) -> str:
            new = None if any(begin <= match.start() < end for begin, end in spans) else change(match["name"].strip())
            if new is None:
                return match.group()
            start, end = match.span("name")
            return text[match.start() : start] + new + text[end : match.end()]

        return OBSIDIAN_LINK.sub(replace, text)

    return _map_paragraphs(markdown, change_paragraph) if "[[" in markdown else markdown


def _moved_page(page: PageId, moved: tuple[PageId, PageId]) -> PageId:
    old_root, new_root = moved
    if page.segments[: len(old_root.segments)] == old_root.segments:
        return PageId(new_root.segments + page.segments[len(old_root.segments) :])
    return page


def _moved_file(path: str, moved: tuple[PageId, PageId]) -> str:
    """Un fichier rangé dans le dossier d'une page déplacée la suit."""
    old_root, new_root = moved
    parts = tuple(path.split("/"))
    if parts[: len(old_root.segments)] == old_root.segments and len(parts) > len(old_root.segments):
        return "/".join(new_root.segments + parts[len(old_root.segments) :])
    return path


def _fragment(href: str) -> str:
    """Le « ?… » et le « #… » d'un lien : ils restent."""
    return href[len(re.split(r"[?#]", href, maxsplit=1)[0]) :]


def _rebased_href(href: str, old: PageId, new: PageId, moved: tuple[PageId, PageId]) -> str:
    if href.startswith("<"):  # entre chevrons : ils restent
        return f"<{_rebased_href(href[1:-1], old, new, moved)}>"
    link = None if _SCHEME.match(href) else resolve_href(old, href)
    if isinstance(link, FileLink):
        return _rebased_file(href, link, new, moved)
    if link is None:
        return href
    wanted = _moved_page(link.target, moved)
    current = resolve_page_href(new, href)
    if current is not None and current.target == wanted:
        return href
    if href.startswith("/"):  # lien depuis la racine du workspace : il le reste
        return _href(["", *wanted.segments]) + _fragment(href)
    return page_href(new, wanted) + _fragment(href)


def _rebased_file(href: str, link: FileLink, new: PageId, moved: tuple[PageId, PageId]) -> str:
    wanted_file = _moved_file(link.path, moved)
    if resolve_href(new, href) == FileLink(wanted_file):
        return href
    if href.startswith("/"):
        return quote("/" + wanted_file, safe="/") + _fragment(href)
    return file_href(new, wanted_file) + _fragment(href)


def fix_links(markdown: str, source: PageId, exists: Callable[[PageId], bool]) -> LinkFix:
    """Corrige les liens écrits avec le chemin d'une page dans le workspace (« accueil/livre/texte.md », comme
    dans l'API) au lieu du chemin relatif à la page source (« livre/texte.md ») ; signale les liens vers des
    pages qui n'existent pas. Un lien juste, externe, ou vers un fichier joint est gardé tel quel."""
    fixed: list[tuple[str, str]] = []
    broken: list[str] = []

    def check(href: str) -> str:
        if _SCHEME.match(href) or href.startswith(("<", "#")):
            return href
        link = resolve_href(source, href)
        if isinstance(link, PageLink) and exists(link.target):
            return href
        path = re.split(r"[?#]", href, maxsplit=1)[0]
        fragment = href[len(path) :]
        try:
            target = PageId.parse(unquote(path).strip("/").removesuffix(_EXTENSION))
        except InvalidPageId:
            target = None
        if target is not None and exists(target):
            correct = page_href(source, target) + fragment
            fixed.append((href, correct))
            return correct
        if isinstance(link, PageLink):
            broken.append(href)
        return href

    return LinkFix(_map_hrefs(markdown, check), tuple(fixed), tuple(broken))


def _map_hrefs(markdown: str, change: Callable[[str], str]) -> str:
    """Applique change à chaque lien du Markdown, sauf dans le code (blocs, et `…` dans la ligne)."""

    def change_paragraph(text: str) -> str:
        """Les lignes d'un même paragraphe : le code dans la ligne (`…`) peut y passer d'une ligne à l'autre."""
        spans = _code_spans(text)
        changes = [
            (match.start("href"), match.end("href"), change(match["href"]))
            for pattern in (_INLINE_HREF, _DEFINITION_HREF)
            for match in pattern.finditer(text)
            if not any(begin <= match.start() < end for begin, end in spans)
        ]
        for start, end, href in sorted(changes, reverse=True):
            text = text[:start] + href + text[end:]
        return text

    return _map_paragraphs(markdown, change_paragraph)


def _map_paragraphs(markdown: str, change: Callable[[str], str | None]) -> str:
    """Applique change à chaque suite de lignes non vides hors des blocs de code ; None : la suite est retirée, avec la
    ligne vide qui la sépare de la suivante (ou de la précédente, en fin de texte)."""
    # Lignes des blocs de code (délimités ou indentés), repérées comme le fait l'affichage.
    code = {
        n
        for token in _md.parse(markdown)
        if token.type in ("fence", "code_block") and token.map
        for n in range(*token.map)
    }
    source = markdown.split("\n")
    lines: list[str] = []
    paragraph: list[str] = []
    for n, line in enumerate([*source, ""]):
        if n in code or line.strip():
            if n not in code:
                paragraph.append(line)
                continue
        if paragraph:
            changed = change("\n".join(paragraph))
            paragraph = []
            if changed is None:
                if n < len(source) and n not in code:
                    continue  # la ligne vide qui la suivait part avec elle
                if lines and not lines[-1].strip():
                    lines.pop()  # en fin de texte, ou avant du code : celle d'avant
            else:
                lines += changed.split("\n")
        lines.append(line)
    return "\n".join(lines[:-1])


# Un lien entier « [texte](lien "titre") », pas une image ; une ligne qui n'est que lui (dans une puce, une case, ou seul).
_LINK = re.compile(rf"(?<!!)\[(?P<text>(?:[^\[\]\\\n]|\\.)*)\]\([ \t]*(?P<href>{_HREF})(?:[ \t]+\"[^\"\n]*\")?[ \t]*\)")
_ONLY_LINK = re.compile(r"[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+(?:\[[ xX]\][ \t]+)?)?(?P<link>.+?)[ \t]*")


def unlink(markdown: str, source: PageId, gone: Callable[[PageId], bool]) -> str:
    """Retire du Markdown de la page source ses liens vers des pages qui n'existent plus (gone) : une ligne qui n'est que
    ce lien (un paragraphe, une puce, une case) est retirée ; un lien dans un texte devient son texte. Le code n'est pas
    touché."""

    def is_gone(href: str) -> bool:
        link = None if _SCHEME.match(href) else resolve_href(source, href.strip("<>"))
        return isinstance(link, PageLink) and gone(link.target)

    def change(text: str) -> str | None:
        spans = _code_spans(text)
        kept = []
        for line in text.split("\n"):
            only = _ONLY_LINK.fullmatch(line)
            link = _LINK.fullmatch(only["link"]) if only else None
            if link and not spans and is_gone(link["href"]):
                continue
            kept.append(line)
        if not kept:
            return None
        text = "\n".join(kept)
        spans = _code_spans(text)
        for match in reversed(list(_LINK.finditer(text))):
            if is_gone(match["href"]) and not any(begin <= match.start() < end for begin, end in spans):
                plain = re.sub(r"\\([\[\]\\])", r"\1", match["text"])
                text = text[: match.start()] + plain + text[match.end() :]
        return text

    return _map_paragraphs(markdown, change)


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

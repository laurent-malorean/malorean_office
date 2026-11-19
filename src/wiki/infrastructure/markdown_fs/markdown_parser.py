"""Markdown → blocs du domaine."""

from __future__ import annotations

import re
import textwrap
from collections.abc import Callable
from typing import Any

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token

from wiki.domain.model import (
    HEADING_LEVELS,
    Block,
    BulletItem,
    Callout,
    CodeBlock,
    ColumnMarker,
    Divider,
    ExternalLink,
    FileLink,
    Heading,
    Link,
    LinkDefinitions,
    ListItem,
    Mark,
    NumberedItem,
    Paragraph,
    Quote,
    Span,
    Todo,
    callout_kind,
    callout_title,
)
from wiki.infrastructure.markdown_fs.obsidian_links import TOKEN as OBSIDIAN_TOKEN, obsidian_links

# Traduit un lien relatif (sans schéma) ; None : le lien n'est pas pris en charge.
LinkResolver = Callable[[str], Link | None]
# Traduit le nom d'un lien Obsidian (vrai : un fichier inclus, « ![[…]] ») ; None : il ne désigne rien.
NameResolver = Callable[[str, bool], Link | None]

_md = MarkdownIt("commonmark").enable("strikethrough")
_md_obsidian = MarkdownIt("commonmark").enable("strikethrough").use(obsidian_links)

# Ouverture / fermeture d'une mise en forme en ligne.
_MARK_TOKENS: dict[str, tuple[Mark, bool]] = {
    "strong_open": (Mark.BOLD, True),
    "strong_close": (Mark.BOLD, False),
    "em_open": (Mark.ITALIC, True),
    "em_close": (Mark.ITALIC, False),
    "s_open": (Mark.STRIKE, True),
    "s_close": (Mark.STRIKE, False),
}

# Éléments en ligne dont seul le texte est conservé.
_TEXT_TOKENS: dict[str, str | None] = {
    "text": None,
    "softbreak": " ",
    "hardbreak": "\n",
}

_LIST_ITEM_TYPES = {"bullet_list_open": BulletItem, "ordered_list_open": NumberedItem}

_CHECKBOX = re.compile(r"^\[([ xX])\](?: |$)")
_CALLOUT_HEADER = re.compile(r"^\[!([^\]\s]+)\]([+-]?)[ \t]*(.*)$")
_COLUMNS_START = re.compile(r"^:::[ \t]*colonnes[ \t]*$")
_COLUMN = re.compile(r"^:::[ \t]*colonne(?:[ \t]+(.*?))?[ \t]*$")
_COLUMNS_END = re.compile(r"^:::[ \t]*$")
_SCHEME = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*):")
_EXTERNAL_SCHEMES = {"http", "https", "mailto"}


def split_header(source: str) -> tuple[str, str]:
    """Sépare l'en-tête brut (« --- … --- », fin de ligne comprise) du corps du fichier."""
    lines = source.split("\n")
    if not lines or lines[0].strip() != "---":
        return "", source
    for end, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return "\n".join(lines[: end + 1]) + "\n", "\n".join(lines[end + 1 :])
    return "", source


def split_front_matter(source: str) -> tuple[dict[str, Any], str]:
    header, body = split_header(source)
    if not header:
        return {}, body
    try:
        meta = yaml.safe_load(header.strip().removeprefix("---").removesuffix("---"))
    except yaml.YAMLError:
        return {}, body
    return (meta if isinstance(meta, dict) else {}), body


def parse_document(
    source: str, resolve_link: LinkResolver | None = None, resolve_name: NameResolver | None = None
) -> tuple[tuple[Block, ...], tuple[str, ...]]:
    """Blocs de premier niveau et, pour chacun, le morceau de Markdown dont il est tiré. Sans resolve_name, un lien
    Obsidian reste le texte écrit."""
    pairs = _Parser(source, resolve_link, resolve_name).parse()
    return tuple(block for block, _ in pairs), tuple(chunk for _, chunk in pairs)


def parse_blocks(
    source: str, resolve_link: LinkResolver | None = None, resolve_name: NameResolver | None = None
) -> tuple[Block, ...]:
    return parse_document(source, resolve_link, resolve_name)[0]


class _Parser:
    def __init__(self, source: str, resolve_link: LinkResolver | None, resolve_name: NameResolver | None) -> None:
        self._source = source
        self._lines = source.split("\n")
        self._resolve_link = resolve_link
        self._resolve_name = resolve_name
        self._md = _md_obsidian if resolve_name else _md

    def parse(self) -> list[tuple[Block, str]]:
        tokens = self._md.parse(self._source)
        pairs: list[tuple[Block, str]] = []
        covered = 0  # lignes déjà attribuées à un bloc
        i = 0
        while i < len(tokens):
            end = _skip_block(tokens, i)
            start, stop = tokens[i].map or (covered, covered)
            pairs.extend(self._uncovered(covered, start))
            pairs.extend(self._block(tokens[i:end]))
            covered = max(covered, stop)
            i = end
        pairs.extend(self._uncovered(covered, len(self._lines)))
        return pairs

    def _uncovered(self, start: int, end: int) -> list[tuple[Block, str]]:
        """Lignes qui ne produisent aucun bloc (définitions de liens « [1]: https://… ») : gardées
        telles quelles, un bloc par groupe de lignes, pour ne pas disparaître à la réécriture du fichier."""
        pairs: list[tuple[Block, str]] = []
        group: list[str] = []
        for line in [*self._lines[start:end], ""]:
            if line.strip():
                group.append(line)
            elif group:
                raw = "\n".join(group).rstrip()
                pairs.append((LinkDefinitions(raw), raw))
                group = []
        return pairs

    def _block(self, tokens: list[Token]) -> list[tuple[Block, str]]:
        """tokens : un bloc de premier niveau complet, de son ouverture à sa fermeture."""
        token = tokens[0]
        chunk = self._chunk(token)
        match token.type:
            case "paragraph_open":
                marker = _column_marker(chunk)
                return [(marker or Paragraph(self._inline(tokens[1])), chunk)]
            case "heading_open" if _heading_level(token) in HEADING_LEVELS:
                return [(Heading(_heading_level(token), self._inline(tokens[1])), chunk)]
            case "bullet_list_open" | "ordered_list_open":
                return self._list_blocks(tokens)
            case "blockquote_open":
                return [(self._callout_or_quote(tokens[1:-1]), chunk)]
            case "hr":
                return [(Divider(), chunk)]
            case "fence" | "code_block":
                return [(CodeBlock(token.content.removesuffix("\n")), chunk)]
        # Bloc non pris en charge : on garde sa source telle quelle.
        raw = self._raw_source(token)
        return [(Paragraph((Span(raw),)), chunk)] if raw else []

    def _list_blocks(self, tokens: list[Token]) -> list[tuple[Block, str]]:
        """Chaque élément d'une liste de premier niveau est un bloc, avec ses sous-éléments."""
        item_type = _LIST_ITEM_TYPES[tokens[0].type]
        pairs: list[tuple[Block, str]] = []
        i = 1
        while i < len(tokens) - 1:
            end = _skip_block(tokens, i)  # tokens[i] est un list_item_open
            opening = tokens[i]
            spans, children = self._container(tokens[i + 1 : end - 1], allow_lists=True)
            blocks = _checkbox_or_item(item_type(spans, tuple(children)))
            if len(blocks) == 1:
                pairs.append((blocks[0], self._chunk(opening)))
            else:
                # Case à cocher : ses sous-éléments deviennent des blocs à part, qui la suivent.
                nested = [t for t in tokens[i:end] if t.type == "list_item_open" and t.level == opening.level + 2]
                start, _ = opening.map or (0, 0)
                pairs.append((blocks[0], self._lines_between(start, nested[0].map[0])))
                for child, child_token in zip(blocks[1:], nested, strict=True):
                    promoted = _checkbox_or_item(child)
                    pairs.append((promoted[0] if len(promoted) == 1 else child, textwrap.dedent(self._chunk(child_token))))
            i = end
        return pairs

    def _chunk(self, token: Token) -> str:
        start, end = token.map or (0, 0)
        return self._lines_between(start, end)

    def _lines_between(self, start: int, end: int) -> str:
        return "\n".join(self._lines[start:end]).rstrip()

    def _list(self, tokens: list[Token]) -> list[ListItem]:
        """tokens : une liste complète, de son ouverture à sa fermeture."""
        item_type = _LIST_ITEM_TYPES[tokens[0].type]
        items = []
        i = 1
        while i < len(tokens) - 1:
            end = _skip_block(tokens, i)  # tokens[i] est un list_item_open
            spans, children = self._container(tokens[i + 1 : end - 1], allow_lists=True)
            items.append(item_type(spans, tuple(children)))
            i = end
        return items

    def _callout_or_quote(self, tokens: list[Token]) -> Callout | Quote:
        """Une citation dont la première ligne est « [!type] titre » est un callout (règles d'Obsidian)."""
        first_line = rest = ""
        if tokens and tokens[0].type == "paragraph_open":
            first_line, _, rest = tokens[1].content.partition("\n")
        header = _CALLOUT_HEADER.match(first_line)
        if not header:
            spans, _ = self._container(tokens, allow_lists=False)
            return Quote(spans)
        name, fold, title = header.groups()
        # Dans un callout, chaque ligne écrite reste une ligne, comme dans Obsidian.
        first = [Paragraph(self._inline_text(rest, line_breaks=True))] if rest.strip() else []
        return Callout(
            callout_kind(name),
            self._inline_text(title) or (Span(callout_title(name)),),
            (*first, *self._nested_blocks(tokens[3:])),
            {"": None, "+": False, "-": True}[fold],
        )

    def _nested_blocks(self, tokens: list[Token]) -> list[Block]:
        """Blocs contenus dans un callout : tous les types, y compris d'autres callouts."""
        blocks: list[Block] = []
        i = 0
        while i < len(tokens):
            end = _skip_block(tokens, i)
            part = tokens[i:end]
            if part[0].type == "paragraph_open":
                blocks.append(Paragraph(self._inline(part[1], line_breaks=True)))
            else:
                blocks.extend(block for block, _ in self._block(part))
            i = end
        return blocks

    def _container(
        self, tokens: list[Token], *, allow_lists: bool, line_breaks: bool = False
    ) -> tuple[tuple[Span, ...], list[ListItem]]:
        """Contenu d'un élément de liste ou d'une citation : texte (un paragraphe par ligne) et sous-listes."""
        texts: list[tuple[Span, ...]] = []
        children: list[ListItem] = []
        i = 0
        while i < len(tokens):
            token = tokens[i]
            end = _skip_block(tokens, i)
            if token.type == "paragraph_open":
                texts.append(self._inline(tokens[i + 1], line_breaks=line_breaks))
            elif allow_lists and token.type in _LIST_ITEM_TYPES:
                children.extend(self._list(tokens[i:end]))
            else:
                raw = self._raw_source(token)
                if raw:
                    texts.append((Span(raw),))
            i = end
        return _join_lines(texts), children

    def _raw_source(self, token: Token) -> str:
        start, end = token.map or (0, 0)
        return textwrap.dedent("\n".join(self._lines[start:end])).strip()

    def _inline_text(self, text: str, *, line_breaks: bool = False) -> tuple[Span, ...]:
        tokens = self._md.parseInline(text.strip())
        return self._inline(tokens[0], line_breaks=line_breaks) if tokens else ()

    def _inline(self, inline: Token, *, line_breaks: bool = False) -> tuple[Span, ...]:
        """line_breaks : un simple retour à la ligne est gardé au lieu de devenir une espace."""
        spans: list[Span] = []
        marks: set[Mark] = set()
        link: Link | None = None
        for child in inline.children or []:
            if child.type in _MARK_TOKENS:
                mark, opening = _MARK_TOKENS[child.type]
                (marks.add if opening else marks.discard)(mark)
            elif child.type == "link_open":
                link = self._link(str(child.attrGet("href") or ""))
            elif child.type == "link_close":
                link = None
            elif child.type == OBSIDIAN_TOKEN:
                _append(spans, self._obsidian_span(child, frozenset(marks), link))
            elif child.type == "code_inline":
                _append(spans, Span(child.content, frozenset(marks | {Mark.CODE}), link))
            elif child.type == "image":
                # Une image jointe à la page est un lien vers son fichier ; une autre garde son texte.
                image = self._link(str(child.attrGet("src") or ""))
                _append(spans, Span(child.content, frozenset(marks), image if isinstance(image, FileLink) else link))
            elif child.type == "softbreak" and line_breaks:
                _append(spans, Span("\n", frozenset(marks), link))
            elif child.type in _TEXT_TOKENS:
                text = _TEXT_TOKENS[child.type] or child.content
                _append(spans, Span(text, frozenset(marks), link))
        return tuple(spans)

    def _obsidian_span(self, token: Token, marks: frozenset[Mark], link: Link | None) -> Span:
        """Un lien Obsidian : son texte affiché, avec ce que désigne son nom (sinon, le lien qui l'entoure)."""
        meta = token.meta
        found = self._resolve_name(meta["name"], meta["embed"]) if self._resolve_name else None
        return Span(meta["label"], marks, found or link)

    def _link(self, href: str) -> Link | None:
        scheme = _SCHEME.match(href)
        if scheme:
            return ExternalLink(href) if scheme.group(1).lower() in _EXTERNAL_SCHEMES else None
        return self._resolve_link(href) if self._resolve_link else None


def _column_marker(line: str) -> ColumnMarker | None:
    """Le repère de colonnes que dit cette ligne seule, ou None."""
    if _COLUMNS_START.match(line):
        return ColumnMarker("start")
    if _COLUMNS_END.match(line):
        return ColumnMarker("end")
    column = _COLUMN.match(line)
    return ColumnMarker("column", column.group(1) or "") if column else None


def _checkbox_or_item(item: ListItem) -> list[Block]:
    """Une puce « [ ] » ou « [x] » est une case à cocher ; ses enfants la suivent."""
    if not isinstance(item, BulletItem) or not item.spans:
        return [item]
    first = item.spans[0]
    match = _CHECKBOX.match(first.text)
    if not match:
        return [item]
    rest = first.text[match.end() :]
    spans = ((Span(rest, first.marks, first.link),) if rest else ()) + item.spans[1:]
    return [Todo(match.group(1) != " ", spans), *item.children]


def _join_lines(texts: list[tuple[Span, ...]]) -> tuple[Span, ...]:
    spans: list[Span] = []
    for n, text in enumerate(texts):
        if n:
            _append(spans, Span("\n"))
        for span in text:
            _append(spans, span)
    return tuple(spans)


def _heading_level(token: Token) -> int:
    return int(token.tag[1:])


def _skip_block(tokens: list[Token], i: int) -> int:
    if tokens[i].nesting != 1:
        return i + 1
    depth = 0
    while i < len(tokens):
        depth += tokens[i].nesting
        i += 1
        if depth == 0:
            return i
    return i


def _append(spans: list[Span], span: Span) -> None:
    if not span.text:
        return
    if spans and spans[-1].marks == span.marks and spans[-1].link == span.link:
        spans[-1] = Span(spans[-1].text + span.text, span.marks, span.link)
    else:
        spans.append(span)

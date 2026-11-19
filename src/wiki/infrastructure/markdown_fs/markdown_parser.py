"""Markdown → blocs du domaine."""

from __future__ import annotations

import re
import textwrap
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
    Divider,
    Heading,
    ListItem,
    Mark,
    NumberedItem,
    Paragraph,
    Quote,
    Span,
    Todo,
    callout_kind,
)

_md = MarkdownIt("commonmark")

# Ouverture / fermeture d'une mise en forme en ligne.
_MARK_TOKENS: dict[str, tuple[Mark, bool]] = {
    "strong_open": (Mark.BOLD, True),
    "strong_close": (Mark.BOLD, False),
    "em_open": (Mark.ITALIC, True),
    "em_close": (Mark.ITALIC, False),
}

# Éléments en ligne dont seul le texte est conservé.
_TEXT_TOKENS: dict[str, str | None] = {
    "text": None,
    "code_inline": None,
    "softbreak": " ",
    "hardbreak": "\n",
}

_LIST_ITEM_TYPES = {"bullet_list_open": BulletItem, "ordered_list_open": NumberedItem}

_CHECKBOX = re.compile(r"^\[([ xX])\](?: |$)")
_CALLOUT_HEADER = re.compile(r"^\[!([^\]\s]+)\][+-]?[ \t]*(.*)$")


def split_front_matter(source: str) -> tuple[dict[str, Any], str]:
    lines = source.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, source
    for end, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            body = "\n".join(lines[end + 1 :])
            try:
                meta = yaml.safe_load("\n".join(lines[1:end]))
            except yaml.YAMLError:
                return {}, body
            return (meta if isinstance(meta, dict) else {}), body
    return {}, source


def parse_blocks(source: str) -> tuple[Block, ...]:
    tokens = _md.parse(source)
    lines = source.split("\n")
    blocks: list[Block] = []
    i = 0
    while i < len(tokens):
        end = _skip_block(tokens, i)
        blocks.extend(_parse_block(tokens[i:end], lines))
        i = end
    return tuple(blocks)


def _parse_block(tokens: list[Token], lines: list[str]) -> list[Block]:
    """tokens : un bloc de premier niveau complet, de son ouverture à sa fermeture."""
    token = tokens[0]
    match token.type:
        case "paragraph_open":
            return [Paragraph(_parse_inline(tokens[1]))]
        case "heading_open" if _heading_level(token) in HEADING_LEVELS:
            return [Heading(_heading_level(token), _parse_inline(tokens[1]))]
        case "bullet_list_open" | "ordered_list_open":
            return [block for item in _parse_list(tokens, lines) for block in _checkbox_or_item(item)]
        case "blockquote_open":
            return [_callout_or_quote(tokens[1:-1], lines)]
        case "hr":
            return [Divider()]
        case "fence" | "code_block":
            return [CodeBlock(token.content.removesuffix("\n"))]
    # Bloc non pris en charge : on garde sa source telle quelle.
    raw = _raw_source(token, lines)
    return [Paragraph((Span(raw),))] if raw else []


def _parse_list(tokens: list[Token], lines: list[str]) -> list[ListItem]:
    """tokens : une liste complète, de son ouverture à sa fermeture."""
    item_type = _LIST_ITEM_TYPES[tokens[0].type]
    items = []
    i = 1
    while i < len(tokens) - 1:
        end = _skip_block(tokens, i)  # tokens[i] est un list_item_open
        spans, children = _parse_container(tokens[i + 1 : end - 1], lines, allow_lists=True)
        items.append(item_type(spans, tuple(children)))
        i = end
    return items


def _callout_or_quote(tokens: list[Token], lines: list[str]) -> Callout | Quote:
    """Une citation dont la première ligne est « [!type] titre » est un callout."""
    first_line = ""
    if tokens and tokens[0].type == "paragraph_open":
        first_line, _, rest = tokens[1].content.partition("\n")
    header = _CALLOUT_HEADER.match(first_line)
    if not header:
        spans, _ = _parse_container(tokens, lines, allow_lists=False)
        return Quote(spans)
    body, _ = _parse_container(tokens[3:], lines, allow_lists=False)
    texts = [_parse_inline_text(rest)] if rest.strip() else []
    if body:
        texts.append(body)
    return Callout(callout_kind(header.group(1)), _parse_inline_text(header.group(2)), _join_lines(texts))


def _parse_inline_text(text: str) -> tuple[Span, ...]:
    tokens = _md.parseInline(text.strip())
    return _parse_inline(tokens[0]) if tokens else ()


def _checkbox_or_item(item: ListItem) -> list[Block]:
    """Une puce « [ ] » ou « [x] » est une case à cocher ; ses enfants la suivent."""
    if not isinstance(item, BulletItem) or not item.spans:
        return [item]
    first = item.spans[0]
    match = _CHECKBOX.match(first.text)
    if not match:
        return [item]
    rest = first.text[match.end() :]
    spans = ((Span(rest, first.marks),) if rest else ()) + item.spans[1:]
    return [Todo(match.group(1) != " ", spans), *item.children]


def _parse_container(
    tokens: list[Token], lines: list[str], *, allow_lists: bool
) -> tuple[tuple[Span, ...], list[ListItem]]:
    """Contenu d'un élément de liste ou d'une citation : texte (un paragraphe par ligne) et sous-listes."""
    texts: list[tuple[Span, ...]] = []
    children: list[ListItem] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        end = _skip_block(tokens, i)
        if token.type == "paragraph_open":
            texts.append(_parse_inline(tokens[i + 1]))
        elif allow_lists and token.type in _LIST_ITEM_TYPES:
            children.extend(_parse_list(tokens[i:end], lines))
        else:
            raw = _raw_source(token, lines)
            if raw:
                texts.append((Span(raw),))
        i = end
    return _join_lines(texts), children


def _join_lines(texts: list[tuple[Span, ...]]) -> tuple[Span, ...]:
    spans: list[Span] = []
    for n, text in enumerate(texts):
        if n:
            _append(spans, Span("\n"))
        for span in text:
            _append(spans, span)
    return tuple(spans)


def _raw_source(token: Token, lines: list[str]) -> str:
    start, end = token.map or (0, 0)
    return textwrap.dedent("\n".join(lines[start:end])).strip()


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


def _parse_inline(inline: Token) -> tuple[Span, ...]:
    spans: list[Span] = []
    marks: set[Mark] = set()
    for child in inline.children or []:
        if child.type in _MARK_TOKENS:
            mark, opening = _MARK_TOKENS[child.type]
            (marks.add if opening else marks.discard)(mark)
        elif child.type in _TEXT_TOKENS:
            text = _TEXT_TOKENS[child.type] or child.content
            _append(spans, Span(text, frozenset(marks)))
    return tuple(spans)


def _append(spans: list[Span], span: Span) -> None:
    if not span.text:
        return
    if spans and spans[-1].marks == span.marks:
        spans[-1] = Span(spans[-1].text + span.text, span.marks)
    else:
        spans.append(span)

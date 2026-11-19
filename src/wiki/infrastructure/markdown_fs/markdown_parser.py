"""Markdown → blocs du domaine."""

from __future__ import annotations

import textwrap
from typing import Any

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token

from wiki.domain.model import HEADING_LEVELS, Block, BulletItem, Heading, ListItem, Mark, NumberedItem, Paragraph, Span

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
        token = tokens[i]
        if token.type == "paragraph_open" and token.level == 0:
            blocks.append(Paragraph(_parse_inline(tokens[i + 1])))
            i += 3
            continue
        if token.type == "heading_open" and _heading_level(token) in HEADING_LEVELS:
            blocks.append(Heading(_heading_level(token), _parse_inline(tokens[i + 1])))
            i += 3
            continue
        if token.type in _LIST_ITEM_TYPES:
            end = _skip_block(tokens, i)
            blocks.extend(_parse_list(tokens[i:end], lines))
            i = end
            continue
        # Bloc non pris en charge : on garde sa source telle quelle.
        raw = _raw_source(token, lines)
        if raw:
            blocks.append(Paragraph((Span(raw),)))
        i = _skip_block(tokens, i)
    return tuple(blocks)


_LIST_ITEM_TYPES = {"bullet_list_open": BulletItem, "ordered_list_open": NumberedItem}


def _parse_list(tokens: list[Token], lines: list[str]) -> list[ListItem]:
    """tokens : une liste complète, de son ouverture à sa fermeture."""
    item_type = _LIST_ITEM_TYPES[tokens[0].type]
    items = []
    i = 1
    while i < len(tokens) - 1:
        end = _skip_block(tokens, i)  # tokens[i] est un list_item_open
        items.append(_parse_list_item(item_type, tokens[i + 1 : end - 1], lines))
        i = end
    return items


def _parse_list_item(item_type: type, tokens: list[Token], lines: list[str]) -> ListItem:
    texts: list[tuple[Span, ...]] = []
    children: list[ListItem] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        end = _skip_block(tokens, i)
        if token.type == "paragraph_open":
            texts.append(_parse_inline(tokens[i + 1]))
        elif token.type in _LIST_ITEM_TYPES:
            children.extend(_parse_list(tokens[i:end], lines))
        else:
            raw = _raw_source(token, lines)
            if raw:
                texts.append((Span(raw),))
        i = end
    return item_type(_join_lines(texts), tuple(children))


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

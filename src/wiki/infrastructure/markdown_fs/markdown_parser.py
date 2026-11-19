"""Markdown → blocs du domaine."""

from __future__ import annotations

from typing import Any

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token

from wiki.domain.model import HEADING_LEVELS, Block, Heading, Mark, Paragraph, Span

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
        # Bloc non pris en charge : on garde sa source telle quelle.
        start, end = token.map or (0, 0)
        raw = "\n".join(lines[start:end]).rstrip()
        if raw:
            blocks.append(Paragraph((Span(raw),)))
        i = _skip_block(tokens, i)
    return tuple(blocks)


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

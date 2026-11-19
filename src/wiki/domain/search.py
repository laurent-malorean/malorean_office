"""Règles de recherche : sans distinction de majuscules ni d'accents, tous les mots doivent être présents."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from wiki.domain.model import Block, CodeBlock, Page, block_spans

_TITLE_BONUS = 1000
_CONTEXT = 60


@dataclass(frozen=True)
class SearchMatch:
    page: Page
    score: int
    snippet: str


def normalize(text: str) -> str:
    """Minuscules sans accents, caractère par caractère : la longueur du texte est conservée."""
    return "".join(unicodedata.normalize("NFD", char)[0].lower() for char in text)


def query_words(query: str) -> list[str]:
    return normalize(query).split()


def page_text(blocks: tuple[Block, ...]) -> str:
    parts = []
    for block in blocks:
        if isinstance(block, CodeBlock):
            parts.append(block.text)
        else:
            parts.append("".join(span.text for span in block_spans(block)))
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def match_page(page: Page, words: list[str]) -> SearchMatch | None:
    if not words:
        return None
    text = page_text(page.blocks)
    title, body = normalize(page.title), normalize(text)
    if not all(word in title or word in body for word in words):
        return None
    score = sum(title.count(word) + body.count(word) for word in words)
    if all(word in title for word in words):
        score += _TITLE_BONUS
    return SearchMatch(page, score, _snippet(text, body, words))


def _snippet(text: str, normalized: str, words: list[str]) -> str:
    positions = [normalized.find(word) for word in words if word in normalized]
    if not positions:
        return text if len(text) <= 2 * _CONTEXT else text[: 2 * _CONTEXT].rstrip() + "…"
    start = max(0, min(positions) - _CONTEXT)
    end = min(len(text), min(positions) + _CONTEXT)
    snippet = text[start:end].strip()
    return ("…" if start > 0 else "") + snippet + ("…" if end < len(text) else "")

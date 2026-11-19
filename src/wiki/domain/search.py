"""Règles de recherche : sans distinction de majuscules ni d'accents, tous les mots doivent être présents."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from wiki.domain.model import Page, PageOutline, PageSummary, page_text  # noqa: F401 (page_text : réexporté)

_TITLE_BONUS = 1000
_CONTEXT = 60


@dataclass(frozen=True)
class SearchMatch:
    page: PageSummary
    score: int
    snippet: str


class _Folding(dict):
    """Chaque caractère, en minuscule sans accent ; calculé à sa première rencontre, puis retenu."""

    def __missing__(self, code: int) -> str:
        folded = self[code] = unicodedata.normalize("NFD", chr(code))[0].lower()
        return folded


_FOLDING = _Folding()


def normalize(text: str) -> str:
    """Minuscules sans accents, caractère par caractère : la longueur du texte est conservée."""
    return text.translate(_FOLDING)


def query_words(query: str) -> list[str]:
    return normalize(query).split()


def match_page(page: Page, words: list[str]) -> SearchMatch | None:
    return match_outline(page.outline, words)


def match_outline(page: PageOutline, words: list[str]) -> SearchMatch | None:
    if not words:
        return None
    text = page.text
    title, body = normalize(page.summary.title), normalize(text)
    if not all(word in title or word in body for word in words):
        return None
    score = sum(title.count(word) + body.count(word) for word in words)
    if all(word in title for word in words):
        score += _TITLE_BONUS
    return SearchMatch(page.summary, score, _snippet(text, body, words))


def _snippet(text: str, normalized: str, words: list[str]) -> str:
    positions = [normalized.find(word) for word in words if word in normalized]
    if not positions:
        return text if len(text) <= 2 * _CONTEXT else text[: 2 * _CONTEXT].rstrip() + "…"
    start = max(0, min(positions) - _CONTEXT)
    end = min(len(text), min(positions) + _CONTEXT)
    snippet = text[start:end].strip()
    return ("…" if start > 0 else "") + snippet + ("…" if end < len(text) else "")

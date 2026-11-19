"""Règles de recherche : sans distinction de majuscules ni d'accents, tous les mots doivent être présents."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from wiki.domain.model import Page, PageSummary, PageText, page_text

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
    return match_text(PageText(page.summary, page_text(page.blocks)), words)


def match_text(page: PageText, words: list[str]) -> SearchMatch | None:
    if not words:
        return None
    text = page.text
    title = normalize(page.page.title) if page.folded_title is None else page.folded_title
    body = normalize(text) if page.folded_text is None else page.folded_text
    if not all(word in title or word in body for word in words):
        return None
    score = sum(title.count(word) + body.count(word) for word in words)
    if all(word in title for word in words):
        score += _TITLE_BONUS
    return SearchMatch(page.page, score, _snippet(text, body, words))


def marked(text: str, words: list[str]) -> list[tuple[str, bool]]:
    """Le texte découpé en morceaux, marqués quand ils sont un des mots cherchés (sans majuscules ni accents) :
    l'interface les met en évidence sans refaire la règle de recherche."""
    folded = normalize(text)
    marks = [False] * len(text)
    for word in words:
        start = folded.find(word)
        while word and start != -1:
            marks[start : start + len(word)] = [True] * len(word)
            start = folded.find(word, start + 1)
    parts: list[tuple[str, bool]] = []
    for char, mark in zip(text, marks):
        if parts and parts[-1][1] == mark:
            parts[-1] = (parts[-1][0] + char, mark)
        else:
            parts.append((char, mark))
    return parts


def _snippet(text: str, normalized: str, words: list[str]) -> str:
    positions = [normalized.find(word) for word in words if word in normalized]
    if not positions:
        return text if len(text) <= 2 * _CONTEXT else text[: 2 * _CONTEXT].rstrip() + "…"
    start = max(0, min(positions) - _CONTEXT)
    end = min(len(text), min(positions) + _CONTEXT)
    snippet = text[start:end].strip()
    return ("…" if start > 0 else "") + snippet + ("…" if end < len(text) else "")

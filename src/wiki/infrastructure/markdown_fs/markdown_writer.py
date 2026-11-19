"""Blocs → Markdown : recompose le corps d'une page à partir du Markdown de chacun de ses blocs."""

from __future__ import annotations

import re

_THEMATIC_BREAK = re.compile(r"^ {0,3}([-*_])( *\1){2,} *$")
_BULLET = re.compile(r"^[-*+](?:\s|$)")
_ORDERED = re.compile(r"^(\d{1,9})([.)])(?=\s|$)")


def assemble(chunks: tuple[str, ...]) -> str:
    """Les éléments consécutifs d'une même liste restent collés ; les autres blocs sont séparés
    par une ligne vide. Les listes numérotées sont renumérotées dans l'ordre."""
    parts: list[str] = []
    previous: str | None = None
    number = 0
    for chunk in chunks:
        kind = _list_kind(chunk)
        same_list = kind is not None and kind == previous
        if kind is not None and kind != "bullet":
            number = number + 1 if same_list else 1
            chunk = _renumber(chunk, number)
        if parts:
            parts.append("\n" if same_list else "\n\n")
        parts.append(chunk)
        previous = kind
    return "".join(parts) + "\n" if parts else ""


def _list_kind(chunk: str) -> str | None:
    first_line = chunk.split("\n", 1)[0]
    if _THEMATIC_BREAK.match(first_line):
        return None
    if _BULLET.match(first_line):
        return "bullet"
    ordered = _ORDERED.match(first_line)
    return f"ordered{ordered.group(2)}" if ordered else None


def _renumber(chunk: str, number: int) -> str:
    """Change le numéro ; les lignes suivantes sont décalées si la largeur du numéro change."""
    first, *rest = chunk.split("\n")
    old = _ORDERED.match(first)
    assert old is not None
    new_marker = f"{number}{old.group(2)}"
    shift = len(new_marker) - len(old.group(0))
    lines = [new_marker + first[old.end() :]]
    for line in rest:
        if shift > 0 and line.strip():
            line = " " * shift + line
        elif shift < 0:
            line = line[min(-shift, len(line) - len(line.lstrip(" "))) :]
        lines.append(line)
    return "\n".join(lines)

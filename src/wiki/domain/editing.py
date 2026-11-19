"""Édition par blocs, comme dans Notion.

Une page est une suite de blocs ; chaque bloc est un morceau de Markdown.
Ces opérations travaillent sur cette suite et en rendent une nouvelle.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

Chunks = tuple[str, ...]


class InvalidBlockPosition(ValueError):
    pass


class SectionNotFound(ValueError):
    pass


class AmbiguousSection(ValueError):
    pass


_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")


def _heading(chunk: str) -> tuple[int, str] | None:
    """(niveau, texte) d'un bloc titre ; None pour un autre bloc."""
    match = _HEADING.match(chunk.strip()) if "\n" not in chunk.strip() else None
    return (len(match[1]), match[2].strip()) if match else None


def section_end(chunks: Chunks, title: str) -> int:
    """La position qui suit le dernier bloc de la section de ce titre."""
    return section_range(chunks, title)[1]


def replace_section(chunks: Chunks, title: str, markdown: str) -> Chunks:
    """Remplace le contenu d'une section (pas son titre) ; un texte vide la vide."""
    start, end = section_range(chunks, title)
    return (*chunks[:start], *((markdown.strip("\n"),) if markdown.strip() else ()), *chunks[end:])


def section_range(chunks: Chunks, title: str) -> tuple[int, int]:
    """(début, fin) des blocs d'une section : après son titre, jusqu'au titre suivant de même niveau ou de niveau
    supérieur, sinon la fin de la page. Titre comparé sans les dièses, espaces ni majuscules."""
    wanted = title.strip().lstrip("#").strip().casefold()
    found = [(n, h[0]) for n, chunk in enumerate(chunks) if (h := _heading(chunk)) and h[1].casefold() == wanted]
    if not found:
        raise SectionNotFound(f"pas de titre « {title.strip()} » dans la page")
    if len(found) > 1:
        raise AmbiguousSection(f"plusieurs titres « {title.strip()} » dans la page")
    start, level = found[0]
    end = next((n for n in range(start + 1, len(chunks)) if (h := _heading(chunks[n])) and h[0] <= level), len(chunks))
    return start + 1, end


def insert_block(chunks: Chunks, position: int, markdown: str) -> Chunks:
    """Insère avant le bloc à cette position ; la position qui suit le dernier bloc ajoute à la fin."""
    _check(position, len(chunks) + 1)
    if not markdown.strip():
        return chunks
    return (*chunks[:position], markdown.strip("\n"), *chunks[position:])


def replace_block(chunks: Chunks, position: int, markdown: str, count: int = 1) -> Chunks:
    """Remplace count blocs consécutifs (un seul par défaut) ; un texte vide les supprime.
    Plusieurs blocs : par exemple une puce qui rejoint, en sous-élément, la puce du dessus."""
    _check(position, len(chunks))
    if count < 1 or position + count > len(chunks):
        raise InvalidBlockPosition(f"impossible de remplacer {count} bloc(s) à partir de {position}")
    replacement = (markdown.strip("\n"),) if markdown.strip() else ()
    return (*chunks[:position], *replacement, *chunks[position + count :])


def delete_block(chunks: Chunks, position: int) -> Chunks:
    _check(position, len(chunks))
    return (*chunks[:position], *chunks[position + 1 :])


def move_block(chunks: Chunks, position: int, offset: int) -> Chunks:
    """Déplace un bloc de offset crans (négatif : vers le haut), comme un glisser-déposer ;
    un déplacement qui dépasse le bord s'arrête au bord."""
    _check(position, len(chunks))
    target = max(0, min(len(chunks) - 1, position + offset))
    moved = list(chunks)
    moved.insert(target, moved.pop(position))
    return tuple(moved)


def _check(position: int, size: int) -> None:
    if not 0 <= position < size:
        raise InvalidBlockPosition(f"position de bloc invalide : {position}")


# Commandes : une opération décrite comme une donnée, pour la transmettre telle quelle.


@dataclass(frozen=True)
class InsertBlock:
    position: int
    markdown: str

    def apply(self, chunks: Chunks) -> Chunks:
        return insert_block(chunks, self.position, self.markdown)


@dataclass(frozen=True)
class ReplaceBlock:
    position: int
    markdown: str
    count: int = 1

    def apply(self, chunks: Chunks) -> Chunks:
        return replace_block(chunks, self.position, self.markdown, self.count)


@dataclass(frozen=True)
class DeleteBlock:
    position: int

    def apply(self, chunks: Chunks) -> Chunks:
        return delete_block(chunks, self.position)


@dataclass(frozen=True)
class MoveBlock:
    position: int
    offset: int

    def apply(self, chunks: Chunks) -> Chunks:
        return move_block(chunks, self.position, self.offset)


BlockEdit = InsertBlock | ReplaceBlock | DeleteBlock | MoveBlock

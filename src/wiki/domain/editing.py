"""Édition par blocs, comme dans Notion.

Une page est une suite de blocs ; chaque bloc est un morceau de Markdown.
Ces opérations travaillent sur cette suite et en rendent une nouvelle.
"""

from __future__ import annotations

from dataclasses import dataclass

Chunks = tuple[str, ...]


class InvalidBlockPosition(ValueError):
    pass


def insert_block(chunks: Chunks, position: int, markdown: str) -> Chunks:
    """Insère avant le bloc à cette position ; la position qui suit le dernier bloc ajoute à la fin."""
    _check(position, len(chunks) + 1)
    if not markdown.strip():
        return chunks
    return (*chunks[:position], markdown.strip("\n"), *chunks[position:])


def replace_block(chunks: Chunks, position: int, markdown: str) -> Chunks:
    """Un bloc remplacé par un texte vide est supprimé."""
    _check(position, len(chunks))
    if not markdown.strip():
        return delete_block(chunks, position)
    return (*chunks[:position], markdown.strip("\n"), *chunks[position + 1 :])


def delete_block(chunks: Chunks, position: int) -> Chunks:
    _check(position, len(chunks))
    return (*chunks[:position], *chunks[position + 1 :])


def move_block(chunks: Chunks, position: int, offset: int) -> Chunks:
    """Monte (-1) ou descend (+1) un bloc d'un cran ; au bord de la page, rien ne bouge."""
    _check(position, len(chunks))
    if offset not in (-1, 1):
        raise InvalidBlockPosition("un bloc se déplace d'un cran à la fois")
    target = position + offset
    if not 0 <= target < len(chunks):
        return chunks
    moved = list(chunks)
    moved[position], moved[target] = moved[target], moved[position]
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

    def apply(self, chunks: Chunks) -> Chunks:
        return replace_block(chunks, self.position, self.markdown)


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

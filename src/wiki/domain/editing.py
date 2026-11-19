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

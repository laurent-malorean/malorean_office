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

"""Format d'un Kanban : un seul fichier ; ## une colonne, ### une carte, #### une partie de la carte."""

from wiki.domain.kanban import Board, Card, Checklist, ChecklistItem, Column, Comment
from wiki.infrastructure.markdown_fs.kanban_format import board_file, read_board

FILE = """---
title: Projet démo
type: kanban
---
## À faire

### Préparer la démo <!-- couleur: rouge -->
Pour **lundi**.

Avec la [maquette](maquette.md).

#### Checklist : Préparation
- [x] Slides
- [ ] Répétition

#### Checklist : Matériel
- [ ] Micro

#### Commentaires
- **laurent** · 2026-10-24 10:12 · Penser au micro
- **clé chatgpt** · 2026-10-24 11:00 · Fait

### Relire le contrat

## En cours

## Fait
"""

BOARD = Board((
    Column("À faire", (
        Card(
            "Préparer la démo",
            description="Pour **lundi**.\n\nAvec la [maquette](maquette.md).",
            checklists=(
                Checklist("Préparation", (ChecklistItem("Slides", True), ChecklistItem("Répétition"))),
                Checklist("Matériel", (ChecklistItem("Micro"),)),
            ),
            comments=(
                Comment("laurent", "2026-10-24 10:12", "Penser au micro"),
                Comment("clé chatgpt", "2026-10-24 11:00", "Fait"),
            ),
            color="rouge",
        ),
        Card("Relire le contrat"),
    )),
    Column("En cours"),
    Column("Fait"),
))


def test_columns_cards_and_their_parts_are_read():
    assert read_board(FILE) == BOARD


def test_a_board_is_written_back_to_the_same_file():
    assert board_file(FILE, BOARD) == FILE


def test_a_new_board_file_without_columns_yet():
    assert read_board("---\ntitle: T\ntype: kanban\n---\n") == Board(())


def test_writing_keeps_the_header_and_replaces_the_body():
    assert board_file("---\ntitle: T\ntype: kanban\nautre: x\n---\nancien\n", Board((Column("Seule"),))) == (
        "---\ntitle: T\ntype: kanban\nautre: x\n---\n## Seule\n"
    )


def test_a_comment_over_several_lines_is_kept():
    board = Board((Column("C", (Card("X", comments=(Comment("laurent", "2026-10-24 10:12", "Ligne 1\nLigne 2"),)),)),))

    assert read_board(board_file("", board)) == board

"""Format d'un Kanban : un seul fichier ; ## une colonne, ### une carte, #### une partie de la carte."""

from wiki.domain.card_body import Checklist, ChecklistItem, Comment
from wiki.domain.kanban import Board, Card, Column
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


def test_the_due_day_of_a_card_follows_its_title_after_its_color():
    file = "---\ntitle: P\ntype: kanban\n---\n## À faire\n\n### Livrer <!-- couleur: rouge --> <!-- échéance: 2026-11-10 -->\nTexte.\n\n### Appeler <!-- échéance: 2026-11-12 -->\n\n### Sans\n"
    board = read_board(file)
    cards = board.columns[0].cards
    assert [(c.title, c.color, c.due) for c in cards] == [("Livrer", "rouge", "2026-11-10"), ("Appeler", "", "2026-11-12"), ("Sans", "", "")]
    assert board_file(file, board) == file.replace("### Sans\n", "### Sans\n").rstrip("\n") + "\n"


def test_a_due_day_that_is_not_a_day_is_ignored():
    board = read_board("---\ntitle: P\ntype: kanban\n---\n## À faire\n\n### Livrer <!-- échéance: bientôt -->\n")
    card = board.columns[0].cards[0]
    assert (card.title, card.due) == ("Livrer", "")


def test_the_tags_of_a_card_follow_its_title_in_a_comment_with_its_other_marks():
    file = "---\ntitle: P\ntype: kanban\n---\n## À faire\n\n### Livrer <!-- couleur: rouge --> <!-- échéance: 2026-11-10 --> <!-- tags: Urgent, Site mobile -->\n\n### Appeler <!-- tags: Client -->\n\n### Sans\n"
    cards = read_board(file).columns[0].cards
    assert [(c.title, c.color, c.due, c.tags) for c in cards] == [
        ("Livrer", "rouge", "2026-11-10", ("Urgent", "Site mobile")), ("Appeler", "", "", ("Client",)), ("Sans", "", "", ()),
    ]
    assert board_file(file, read_board(file)) == file


def test_the_text_of_a_card_is_read_in_any_order_of_its_parts():
    file = "---\ntitle: P\ntype: kanban\n---\n## À faire\n\n### Livrer\nTexte.\n\n#### Commentaires\n- **laurent** · 2026-11-02 10:12 · Un\n\n#### Checklist : Après\n- [x] Fait\n"
    card = read_board(file).columns[0].cards[0]
    assert (card.description, [c.name for c in card.checklists], [m.text for m in card.comments]) == ("Texte.", ["Après"], ["Un"])

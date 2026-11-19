"""Format d'un Kanban : la page du tableau donne ses colonnes (propriété « colonnes ») ; chaque carte est une page sous le tableau,
ses champs en propriétés, son corps en texte. Un ancien tableau, tout entier dans le texte de sa page (## une colonne, ### une
carte, #### une partie de la carte), se lit encore, le temps d'être rangé en pages."""

from wiki.domain.card_body import Checklist, ChecklistItem, Comment
from wiki.domain.kanban import Board, Card, Column
from wiki.infrastructure.markdown_fs.kanban_format import board_file, card_file, read_board, read_card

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
            column="À faire",
            rank=1,
        ),
        Card("Relire le contrat", column="À faire", rank=2),
    )),
    Column("En cours"),
    Column("Fait"),
))


def test_columns_cards_and_their_parts_are_read():
    assert read_board(FILE) == BOARD


def test_an_old_board_loses_its_text_once_its_columns_are_written():
    assert board_file(FILE, Board((Column("À faire"), Column("Fait")))) == "---\ntitle: Projet démo\ntype: kanban\ncolonnes: [À faire, Fait]\n---\n"


def test_a_new_board_has_the_three_columns_until_it_writes_its_own():
    assert read_board("---\ntitle: T\ntype: kanban\n---\n") == Board((Column("À faire"), Column("En cours"), Column("Fait")))


def test_the_columns_of_a_board_are_in_its_header_and_its_text_is_kept():
    file = "---\ntitle: T\ntype: kanban\ncolonnes: [À faire, Fait]\nautre: x\n---\nDes notes.\n"

    assert read_board(file) == Board((Column("À faire"), Column("Fait")))
    assert board_file(file, Board((Column("Fait"), Column("Revue")))) == (
        "---\ntitle: T\ntype: kanban\ncolonnes: [Fait, Revue]\nautre: x\n---\nDes notes.\n"
    )


def test_a_text_without_columns_is_not_an_old_board_and_is_kept():
    file = "---\ntitle: T\ntype: kanban\n---\nDes notes écrites dans Obsidian.\n"

    assert read_board(file) == Board((Column("À faire"), Column("En cours"), Column("Fait")))
    assert board_file(file, Board((Column("À faire"),))).endswith("---\nDes notes écrites dans Obsidian.\n")


CARD_FILE = """---
title: Préparer la démo
type: kanban-carte
colonne: En cours
rang: '2'
couleur: rouge
echeance: '2026-11-10'
tags: Urgent, Site mobile
---
Pour **lundi**.

#### Checklist : Préparation
- [x] Slides

#### Commentaires
- **laurent** · 2026-10-24 10:12 · Penser au micro
"""

CARD = Card("Préparer la démo", "Pour **lundi**.", (Checklist("Préparation", (ChecklistItem("Slides", True),)),),
            (Comment("laurent", "2026-10-24 10:12", "Penser au micro"),), "rouge", "2026-11-10", ("Urgent", "Site mobile"), "En cours", 2)


def test_a_card_is_a_page_with_its_fields_as_properties_and_its_body_as_text():
    assert read_card(CARD_FILE) == CARD
    assert card_file("", CARD) == CARD_FILE


def test_writing_a_card_rewrites_its_lines_keeps_the_others_and_drops_what_it_no_longer_has():
    file = CARD_FILE.replace("tags: Urgent, Site mobile\n", "tags: Urgent, Site mobile\nnote: écrite à la main\n")

    written = card_file(file, Card("Préparer la démo", column="Fait", rank=1))

    assert written == "---\ntitle: Préparer la démo\ntype: kanban-carte\ncolonne: Fait\nrang: '1'\nnote: écrite à la main\n---\n"


def test_the_due_day_of_a_card_follows_its_title_after_its_color():
    file = "---\ntitle: P\ntype: kanban\n---\n## À faire\n\n### Livrer <!-- couleur: rouge --> <!-- échéance: 2026-11-10 -->\nTexte.\n\n### Appeler <!-- échéance: 2026-11-12 -->\n\n### Sans\n"
    board = read_board(file)
    cards = board.columns[0].cards
    assert [(c.title, c.color, c.due) for c in cards] == [("Livrer", "rouge", "2026-11-10"), ("Appeler", "", "2026-11-12"), ("Sans", "", "")]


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


def test_the_text_of_a_card_is_read_in_any_order_of_its_parts():
    file = "---\ntitle: P\ntype: kanban\n---\n## À faire\n\n### Livrer\nTexte.\n\n#### Commentaires\n- **laurent** · 2026-11-02 10:12 · Un\n\n#### Checklist : Après\n- [x] Fait\n"
    card = read_board(file).columns[0].cards[0]
    assert (card.description, [c.name for c in card.checklists], [m.text for m in card.comments]) == ("Texte.", ["Après"], ["Un"])

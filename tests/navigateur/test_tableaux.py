"""Kanban, comme Trello : « /kanban » crée un tableau ; colonnes et cartes (une page chacune) ; une carte ouverte a une
description, des checklists, des commentaires et une couleur."""

from playwright.sync_api import expect

from wiki.domain.card_body import checklist_markdown, comments_markdown
from wiki.domain.kanban import board_of
from wiki.infrastructure.markdown_fs.kanban_format import read_board, read_card

FILE = "accueil/glossaire-metier/projet.md"
HEADER = "---\ntitle: Projet\ntype: kanban\n---\n"
CARDS = FILE.removesuffix(".md")  # le dossier de ses cartes


def _card(card) -> str:
    marks = "".join(f" <!-- {name}: {value} -->" for name, value in (("couleur", card.color), ("échéance", card.due), ("tags", ", ".join(card.tags))) if value)
    parts = [f"### {card.title}{marks}" + (f"\n{card.description}" if card.description else "")]
    parts += [checklist_markdown(checklist) for checklist in card.checklists]
    return "\n\n".join(parts + ([comments_markdown(card.comments)] if card.comments else []))


def body(wiki):
    """Le tableau écrit comme dans un seul fichier (## une colonne, ### une carte et ses repères, son texte) : recomposé à partir
    de la page du tableau (ses colonnes) et des pages de ses cartes, pour le lire d'un coup d'œil."""
    folder = wiki.racine / "exemple1" / "wiki" / CARDS
    cards = [read_card(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("*.md"))] if folder.is_dir() else []
    columns = [column.title for column in read_board(wiki.fichier(FILE)).columns]
    board = board_of(columns, cards)
    text = "\n\n".join("\n\n".join([f"## {column.title}", *map(_card, column.cards)]) for column in board.columns)
    return text + "\n" if text else ""


def saved(wiki, expected):
    """Attend que le tableau contienne ce Markdown (l'enregistrement suit chaque changement)."""
    for _ in range(50):
        if body(wiki) == expected:
            return
        wiki.page.wait_for_timeout(100)
    assert body(wiki) == expected


def card_file(wiki, name, title, column, rank, text=""):
    """Une carte écrite ailleurs (une IA, Obsidian) : sa page sous le tableau."""
    wiki.ecrire(f"{CARDS}/{name}.md", f"---\ntitle: {title}\ntype: kanban-carte\ncolonne: {column}\nrang: {rank}\n---\n{text}")


def open_board(wiki, markdown):
    """Un tableau écrit comme avant, tout entier dans le texte de sa page : rangé en pages, une par carte, à son ouverture."""
    wiki.ecrire(FILE, HEADER + markdown)
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Projet](glossaire-metier/projet.md)\n")
    page = wiki.ouvrir("accueil/glossaire-metier/projet", "Projet")
    if "\n### " in f"\n{markdown}":
        page.wait_for_timeout(800)  # ses cartes rangées en pages : l'écran se relit une fois
    return page


def column(page, title):
    return page.locator(".kanban-column").filter(has=page.locator(".kanban-column-title", has_text=title))


def test_kanban_creates_a_board_with_three_columns(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".blocks-end")
    page.keyboard.type("/kanban")
    page.keyboard.press("Enter")
    page.get_by_label("Nom du tableau").fill("Projet")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Projet")
    expect(page.locator(".kanban-column-title")).to_have_text(["À faire", "En cours", "Fait"])
    assert "type: kanban" in wiki.fichier(FILE)


def test_cards_and_columns_are_added_renamed_and_deleted(wiki):
    page = open_board(wiki, "## À faire\n\n## Fait\n")

    column(page, "À faire").get_by_role("button", name="Ajouter une carte").click()
    page.keyboard.type("Préparer la démo")
    page.keyboard.press("Enter")
    page.keyboard.type("Relire le contrat")
    page.keyboard.press("Enter")
    page.keyboard.press("Escape")
    saved(wiki, "## À faire\n\n### Préparer la démo\n\n### Relire le contrat\n\n## Fait\n")

    page.get_by_role("button", name="Ajouter une colonne").click()
    page.keyboard.type("En revue")
    page.keyboard.press("Enter")
    saved(wiki, "## À faire\n\n### Préparer la démo\n\n### Relire le contrat\n\n## Fait\n\n## En revue\n")

    column(page, "En revue").locator(".kanban-column-title").click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("Revue")
    page.keyboard.press("Enter")
    column(page, "Revue").get_by_role("button", name="Supprimer la colonne").click()
    saved(wiki, "## À faire\n\n### Préparer la démo\n\n### Relire le contrat\n\n## Fait\n")


def test_cards_are_dragged_to_another_column_or_reordered(wiki):
    page = open_board(wiki, "## À faire\n\n### A\n\n### B\n\n## Fait\n")
    card = lambda title: page.locator(".kanban-card", has_text=title)  # noqa: E731

    card("B").drag_to(card("A"), target_position={"x": 20, "y": 2})
    saved(wiki, "## À faire\n\n### B\n\n### A\n\n## Fait\n")

    card("A").drag_to(column(page, "Fait").locator(".kanban-cards"))
    saved(wiki, "## À faire\n\n### B\n\n## Fait\n\n### A\n")


def test_columns_are_reordered_by_dragging_their_title(wiki):
    page = open_board(wiki, "## À faire\n\n## En cours\n\n## Fait\n")

    column(page, "Fait").locator(".kanban-column-header").drag_to(column(page, "À faire").locator(".kanban-column-header"), target_position={"x": 5, "y": 5})

    saved(wiki, "## Fait\n\n## À faire\n\n## En cours\n")


def test_an_open_card_has_a_description_then_checklists_and_comments(wiki):
    page = open_board(wiki, "## À faire\n\n### Préparer la démo\n")
    page.locator(".kanban-card", has_text="Préparer la démo").click()
    dialog = page.locator("dialog.kanban-dialog[open]")
    sections = dialog.locator(".kanban-section-title")
    expect(sections).to_have_text(["Description", "Tags", "Checklists", "Commentaires"])  # la description en haut

    dialog.get_by_role("button", name="Modifier la description").click()
    dialog.locator(".kanban-description-input").fill("Pour **lundi**.")
    dialog.get_by_role("button", name="Enregistrer la description").click()
    expect(dialog.locator(".kanban-description strong")).to_have_text("lundi")

    for name, items in (("Préparation", ["Slides", "Répétition"]), ("Matériel", ["Micro"])):
        dialog.get_by_role("button", name="Ajouter une checklist").click()
        page.keyboard.type(name)
        page.keyboard.press("Enter")
        checklist = dialog.locator(".kanban-checklist").filter(has=page.locator(".kanban-checklist-name", has_text=name))
        checklist.get_by_role("button", name="Ajouter un élément").click()
        for item in items:
            page.keyboard.type(item)
            page.keyboard.press("Enter")
        page.keyboard.press("Escape")
    dialog.get_by_role("checkbox", name="Slides").check()
    expect(dialog.locator(".kanban-checklist").first.locator(".kanban-progress")).to_have_text("50 %")

    dialog.get_by_label("Écrire un commentaire").fill("Penser au micro")
    dialog.get_by_role("button", name="Commenter").click()
    expect(dialog.locator(".kanban-comment-author")).to_have_text("testeur")
    for _ in range(50):  # enregistré : la date est celle du wiki, lue dans le fichier
        if "Penser au micro" in body(wiki):
            break
        page.wait_for_timeout(100)

    saved(wiki, "## À faire\n\n### Préparer la démo\nPour **lundi**.\n\n#### Checklist : Préparation\n- [x] Slides\n- [ ] Répétition\n\n"
                "#### Checklist : Matériel\n- [ ] Micro\n\n#### Commentaires\n- **testeur** · " + body(wiki).split("- **testeur** · ")[1])
    assert body(wiki).endswith(" · Penser au micro\n")

    page.keyboard.press("Escape")
    card = page.locator(".kanban-card", has_text="Préparer la démo")
    expect(card.locator(".kanban-badge-checklist")).to_have_text("1/3")
    expect(card.locator(".kanban-badge-comments")).to_have_text("1")


def test_a_comment_is_edited_or_deleted_by_its_author(wiki):
    page = open_board(wiki, "## À faire\n\n### X\n\n#### Commentaires\n- **testeur** · 2026-10-24 10:12 · Premier\n- **autre** · 2026-10-24 11:00 · D'un autre\n")
    page.locator(".kanban-card", has_text="X").click()
    dialog = page.locator("dialog.kanban-dialog[open]")
    mine = dialog.locator(".kanban-comment", has_text="Premier")

    expect(dialog.locator(".kanban-comment", has_text="D'un autre").get_by_role("button")).to_have_count(0)
    mine.get_by_role("button", name="Modifier le commentaire").click()
    editing = dialog.locator(".kanban-comment").filter(has=page.locator("textarea"))
    editing.locator("textarea").fill("Premier, corrigé")
    editing.get_by_role("button", name="Enregistrer le commentaire").click()
    saved(wiki, "## À faire\n\n### X\n\n#### Commentaires\n- **testeur** · 2026-10-24 10:12 · Premier, corrigé\n- **autre** · 2026-10-24 11:00 · D'un autre\n")

    dialog.locator(".kanban-comment", has_text="Premier, corrigé").get_by_role("button", name="Supprimer le commentaire").click()
    saved(wiki, "## À faire\n\n### X\n\n#### Commentaires\n- **autre** · 2026-10-24 11:00 · D'un autre\n")


def test_a_card_is_colored_renamed_and_deleted(wiki):
    page = open_board(wiki, "## À faire\n\n### X\n")
    page.locator(".kanban-card", has_text="X").click()
    dialog = page.locator("dialog.kanban-dialog[open]")

    dialog.get_by_role("button", name="Vert").click()
    dialog.locator(".kanban-dialog-title").fill("Y")
    dialog.locator(".kanban-dialog-title").press("Enter")
    saved(wiki, "## À faire\n\n### Y <!-- couleur: vert -->\n")

    dialog.get_by_role("button", name="Supprimer la carte").click()
    page.locator("dialog.confirm[open]").get_by_role("button", name="Supprimer").click()
    saved(wiki, "## À faire\n")
    expect(page.locator(".kanban-card")).to_have_count(0)


def test_after_a_network_cut_the_next_change_is_saved_with_the_lost_one(wiki):
    page = open_board(wiki, "## À faire\n")
    cut = "**/api/workspaces/*/kanban-cards/**"
    page.route(cut, lambda route: route.abort())
    column(page, "À faire").get_by_role("button", name="Ajouter une carte").click()
    page.keyboard.type("Préparer la démo")
    page.keyboard.press("Enter")
    expect(page.locator(".toast.error").first).to_be_visible()

    page.unroute(cut)
    page.keyboard.type("Relire le contrat")
    page.keyboard.press("Enter")

    saved(wiki, "## À faire\n\n### Préparer la démo\n\n### Relire le contrat\n")


def test_a_change_made_while_another_column_changed_elsewhere_keeps_both(wiki):
    page = open_board(wiki, "## À faire\n\n## Fait\n")
    page.wait_for_timeout(800)  # mise à jour en direct branchée
    column(page, "À faire").get_by_role("button", name="Ajouter une carte").click()
    page.keyboard.type("Préparer la démo")
    card_file(wiki, "ecrit-par-une-ia", "Écrit par une IA", "Fait", 1)
    page.wait_for_timeout(1500)

    page.keyboard.press("Enter")
    page.keyboard.press("Escape")

    saved(wiki, "## À faire\n\n### Préparer la démo\n\n## Fait\n\n### Écrit par une IA\n")


def test_a_late_reading_of_the_board_does_not_undo_a_change_made_meanwhile(wiki):
    """Après un commentaire, le tableau est relu (signé par le wiki). Un changement fait pendant ce temps n'est pas
    défait par la relecture arrivée en retard, ni effacé du fichier par l'enregistrement suivant."""
    page = open_board(wiki, "## À faire\n\n### Démo\n\n## Fait\n")
    page.locator(".kanban-card", has_text="Démo").click()
    held, holding = [], [True]
    page.route("**/kanban/**", lambda route: held.append(route) if holding[0] and route.request.method == "GET" else route.continue_())
    page.get_by_label("Écrire un commentaire").fill("Penser au micro")
    page.get_by_role("button", name="Commenter").click()  # enregistré, puis relu : la relecture est retenue
    for _ in range(50):
        if held:
            break
        page.wait_for_timeout(50)
    page.get_by_role("button", name="Rouge").click()  # changé pendant la relecture
    holding[0] = False
    held.pop().continue_()  # la relecture arrive en retard
    page.wait_for_timeout(300)
    page.keyboard.press("Escape")
    column(page, "Fait").get_by_role("button", name="Ajouter une carte").click()  # l'enregistrement suivant
    page.keyboard.type("Bilan")
    page.keyboard.press("Enter")

    for _ in range(50):
        if "### Bilan" in body(wiki):
            break
        page.wait_for_timeout(100)
    assert "### Démo <!-- couleur: rouge -->" in body(wiki) and "Penser au micro" in body(wiki) and "### Bilan" in body(wiki)


def test_a_change_that_could_not_be_sent_is_kept_even_if_the_board_can_be_read_again(wiki):
    """Coupure pendant l'enregistrement seulement : le tableau relu ne remplace pas ce qui n'a pas pu partir."""
    page = open_board(wiki, "## À faire\n")
    cut = [True]
    page.route("**/kanban-cards/**", lambda route: route.abort() if cut[0] else route.continue_())
    column(page, "À faire").get_by_role("button", name="Ajouter une carte").click()
    page.keyboard.type("Préparer la démo")
    page.keyboard.press("Enter")
    expect(page.locator(".toast.error").first).to_be_visible()

    cut[0] = False
    expect(page.locator(".kanban-card", has_text="Préparer la démo")).to_be_visible()  # toujours à l'écran
    page.keyboard.type("Relire le contrat")
    page.keyboard.press("Enter")

    saved(wiki, "## À faire\n\n### Préparer la démo\n\n### Relire le contrat\n")


def test_a_change_made_while_the_same_column_changed_elsewhere_keeps_both(wiki):
    page = open_board(wiki, "## À faire\n\n### Démo\n\n## Fait\n")
    page.wait_for_timeout(800)  # mise à jour en direct branchée
    column(page, "À faire").get_by_role("button", name="Ajouter une carte").click()
    page.keyboard.type("Préparer la démo")
    card_file(wiki, "ecrit-par-une-ia", "Écrit par une IA", "À faire", 2)
    page.wait_for_timeout(1500)

    page.keyboard.press("Enter")
    page.keyboard.press("Escape")

    # Les deux cartes sont gardées ; ajoutées toutes deux après « Démo », la nôtre vient après celle d'ailleurs.
    saved(wiki, "## À faire\n\n### Démo\n\n### Écrit par une IA\n\n### Préparer la démo\n\n## Fait\n")


def test_cancelling_the_edit_of_a_description_changes_nothing(wiki):
    page = open_board(wiki, "## À faire\n\n### Préparer la démo\nTexte d'origine.\n")
    page.locator(".kanban-card", has_text="Préparer la démo").click()
    dialog = page.locator("dialog.kanban-dialog[open]")

    dialog.get_by_role("button", name="Modifier la description").click()
    dialog.locator(".kanban-description-input").fill("Brouillon jamais enregistré")
    dialog.get_by_role("button", name="Annuler").click()

    expect(dialog.locator(".kanban-description-input")).to_have_count(0)
    expect(dialog.locator(".kanban-description")).to_have_text("Texte d'origine.")
    assert "Brouillon" not in body(wiki)

"""Kanban : rechercher une carte par un mot (titre ou description), sans compter majuscules ni accents."""

from playwright.sync_api import expect

from tests.navigateur.test_tableaux import column, open_board

BOARD = (
    "## À faire\n\n### Préparer la démo\nChez Éléonore.\n\n### Relire le contrat\n\n"
    "## Fait\n\n### Démo livrée\n"
)


def cards(page, title):
    return column(page, title).locator(".kanban-card-title")


def test_searching_shows_only_the_cards_with_the_word_in_every_column(wiki):
    page = open_board(wiki, BOARD)

    page.get_by_label("Rechercher une carte").fill("DEMO")

    expect(cards(page, "À faire")).to_have_text(["Préparer la démo"])
    expect(cards(page, "Fait")).to_have_text(["Démo livrée"])
    expect(column(page, "À faire").locator(".kanban-count")).to_have_text("1")


def test_the_word_is_also_looked_for_in_the_description_without_accents(wiki):
    page = open_board(wiki, BOARD)

    page.get_by_label("Rechercher une carte").fill("eleonore")

    expect(cards(page, "À faire")).to_have_text(["Préparer la démo"])
    expect(cards(page, "Fait")).to_have_count(0)


def test_emptying_the_search_shows_every_card_again(wiki):
    page = open_board(wiki, BOARD)
    search = page.get_by_label("Rechercher une carte")
    search.fill("contrat")
    expect(cards(page, "À faire")).to_have_text(["Relire le contrat"])

    search.fill("")

    expect(cards(page, "À faire")).to_have_text(["Préparer la démo", "Relire le contrat"])


def test_cards_cannot_be_dragged_while_a_search_hides_some_of_them(wiki):
    page = open_board(wiki, BOARD)
    page.get_by_label("Rechercher une carte").fill("démo")
    expect(page.locator(".kanban-card").first).to_have_attribute("draggable", "false")

    page.get_by_label("Rechercher une carte").fill("")

    expect(page.locator(".kanban-card").first).to_have_attribute("draggable", "true")


def test_an_open_card_is_the_one_clicked_even_when_the_search_hides_others(wiki):
    page = open_board(wiki, BOARD)
    page.get_by_label("Rechercher une carte").fill("contrat")

    page.locator(".kanban-card", has_text="Relire le contrat").click()

    expect(page.locator("dialog.kanban-dialog[open] .kanban-dialog-title")).to_have_value("Relire le contrat")


def test_a_card_dropped_anywhere_on_a_column_goes_last_even_when_the_column_is_empty(wiki):
    page = open_board(wiki, "## À faire\n\n### Préparer la démo\n\n### Relire le contrat\n\n## En cours\n\n## Fait\n")

    column(page, "À faire").locator(".kanban-card", has_text="Préparer").drag_to(column(page, "En cours").locator(".kanban-column-header"))
    column(page, "À faire").locator(".kanban-card", has_text="Relire").drag_to(column(page, "En cours").locator(".kanban-add-card"))

    expect(cards(page, "En cours")).to_have_text(["Préparer la démo", "Relire le contrat"])
    expect(cards(page, "À faire")).to_have_count(0)

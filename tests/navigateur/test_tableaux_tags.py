"""Kanban : des tags colorés sur les cartes (plusieurs par carte, créés depuis la carte) et un filtre par tag."""

from playwright.sync_api import expect

from tests.navigateur.test_tableaux import FILE, column, open_board

BOARD = (
    "## À faire\n\n### Livrer <!-- tags: Urgent, Site mobile -->\n\n### Relire le contrat <!-- tags: Client -->\n\n"
    "### Appeler\n\n## Fait\n\n### Maquette <!-- tags: Site mobile -->\n"
)


def titles(page, column_title):
    return column(page, column_title).locator(".kanban-card-title")


def file_has(wiki, text):
    for _ in range(50):
        if text in wiki.fichier(FILE):
            return
        wiki.page.wait_for_timeout(100)
    assert text in wiki.fichier(FILE)


def test_a_card_shows_its_tags_and_the_board_offers_one_filter_button_per_tag(wiki):
    page = open_board(wiki, BOARD)

    expect(page.locator(".kanban-card", has_text="Livrer").locator(".kanban-tag")).to_have_text(["Urgent", "Site mobile"])
    expect(page.locator(".kanban-tag-filter .kanban-tag")).to_have_text(["Client", "Site mobile", "Urgent"])  # sans doublon, alphabétique


def test_a_tag_is_added_from_the_card_and_the_next_one_follows(wiki):
    page = open_board(wiki, "## À faire\n\n### Appeler\n")
    page.locator(".kanban-card", has_text="Appeler").click()
    dialog = page.locator("dialog.kanban-dialog[open]")

    dialog.get_by_label("Ajouter un tag").fill("Client")
    dialog.get_by_label("Ajouter un tag").press("Enter")
    expect(dialog.locator(".kanban-tag")).to_have_text(["Client×"])
    dialog.get_by_label("Ajouter un tag").fill("Urgent")
    dialog.get_by_label("Ajouter un tag").press("Enter")

    expect(dialog.locator(".kanban-tag")).to_have_text(["Client×", "Urgent×"])
    file_has(wiki, "### Appeler <!-- tags: Client, Urgent -->")


def test_a_tag_is_removed_from_the_card(wiki):
    page = open_board(wiki, BOARD)
    page.locator(".kanban-card", has_text="Livrer").click()

    page.locator("dialog.kanban-dialog[open]").get_by_role("button", name="Retirer le tag Urgent").click()

    file_has(wiki, "### Livrer <!-- tags: Site mobile -->")


def test_a_tag_keeps_the_same_color_everywhere(wiki):
    page = open_board(wiki, BOARD)

    classes = [page.locator(".kanban-tag", has_text="Site mobile").nth(i).get_attribute("class") for i in range(3)]
    colors = {next(c for c in cls.split() if c.startswith("color-")) for cls in classes}
    assert len(colors) == 1


def test_clicking_tags_shows_the_cards_with_at_least_one_of_them(wiki):
    page = open_board(wiki, BOARD)
    filters = page.locator(".kanban-tag-filter")

    filters.get_by_role("button", name="Site mobile").click()
    expect(titles(page, "À faire")).to_have_text(["Livrer"])
    expect(titles(page, "Fait")).to_have_text(["Maquette"])

    filters.get_by_role("button", name="Client").click()  # cumulés
    expect(titles(page, "À faire")).to_have_text(["Livrer", "Relire le contrat"])

    filters.get_by_role("button", name="Site mobile").click()
    filters.get_by_role("button", name="Client").click()  # plus rien de coché : tout revient
    expect(titles(page, "À faire")).to_have_text(["Livrer", "Relire le contrat", "Appeler"])


def test_the_tag_filter_adds_to_the_search_and_stops_dragging(wiki):
    page = open_board(wiki, BOARD)
    page.locator(".kanban-tag-filter").get_by_role("button", name="Site mobile").click()
    expect(page.locator(".kanban-card").first).to_have_attribute("draggable", "false")

    page.get_by_label("Rechercher une carte").fill("maquette")

    expect(titles(page, "À faire")).to_have_count(0)
    expect(titles(page, "Fait")).to_have_text(["Maquette"])


def test_a_board_without_tags_shows_no_tag_filter(wiki):
    page = open_board(wiki, "## À faire\n\n### Appeler\n")

    expect(page.locator(".kanban-tag-filter")).to_be_hidden()

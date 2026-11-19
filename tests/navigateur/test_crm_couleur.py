"""CRM : une action peut avoir une couleur, l'une de celles des projets : choisie dans sa fenêtre, montrée sur sa carte,
retirée par « Sans couleur »."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, board_column, open_board, saved

DEVIS = f"{ACTIONS}/devis.md"


def test_a_color_is_chosen_in_the_window_shown_on_the_card_then_removed(wiki):
    page = open_board(wiki)
    card = board_column(page, "TODO").locator(".kanban-card", has_text="Demande de devis")
    card.click()
    colors = page.get_by_role("group", name="Couleur de l'action")

    colors.get_by_role("button", name="rose").click()
    saved(wiki, DEVIS, "couleur: rose\n")
    expect(colors.get_by_role("button", name="rose")).to_have_attribute("aria-pressed", "true")
    expect(card).to_have_attribute("data-color", "rose")

    colors.get_by_role("button", name="Sans couleur").click()
    saved(wiki, DEVIS, "couleur:", present=False)
    expect(card).not_to_have_attribute("data-color", "rose")

"""CRM : une action porte des tags, comme une carte de Kanban : ajoutés depuis sa fenêtre, montrés sur sa carte, et sous la
recherche un bouton par tag du CRM filtre le Kanban."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, board_column, open_board, saved

DEVIS = f"{ACTIONS}/devis.md"


def test_tags_are_added_in_the_window_shown_on_the_card_and_removed(wiki):
    page = open_board(wiki)
    card = board_column(page, "TODO").locator(".kanban-card", has_text="Demande de devis")
    card.click()
    field = page.locator("dialog.crm-dialog").get_by_label("Ajouter un tag")

    field.fill("Urgent")
    field.press("Enter")
    saved(wiki, DEVIS, "tags: [Urgent]\n")
    page.locator("dialog.crm-dialog").get_by_label("Ajouter un tag").fill("Salon")
    page.locator("dialog.crm-dialog").get_by_label("Ajouter un tag").press("Enter")
    saved(wiki, DEVIS, "tags: [Urgent, Salon]\n")
    expect(card.locator(".kanban-tag")).to_have_text(["Urgent", "Salon"])

    page.locator("dialog.crm-dialog").get_by_role("button", name="Retirer le tag Urgent").click()
    saved(wiki, DEVIS, "tags: [Salon]\n")
    expect(card.locator(".kanban-tag")).to_have_text(["Salon"])


def test_a_tag_button_under_the_search_filters_the_board(wiki):
    page = open_board(wiki)
    wiki.ecrire(DEVIS, wiki.fichier(DEVIS).replace("entreprise: NODATA\n", "entreprise: NODATA\ntags: Urgent\n"))
    page.reload()
    filters = page.get_by_role("group", name="Filtrer les actions par tag")
    titles = page.locator(".crm-board .crm-card-title")
    expect(titles).to_have_count(2)

    filters.get_by_role("button", name="Urgent").click()
    expect(titles).to_have_text(["Demande de devis"])

    filters.get_by_role("button", name="Urgent").click()
    expect(titles).to_have_count(2)

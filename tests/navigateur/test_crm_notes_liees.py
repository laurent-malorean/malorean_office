"""CRM : les notes liées d'une action : on lie une note du workspace depuis la fenêtre de l'action (recherche), la carte en montre le
nombre, un clic sur la note l'ouvre, « × » la délie ; le fichier les écrit `notes: ['[[titre]]']`."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, DEVIS, board_column, open_board, saved

FILE = f"{ACTIONS}/{DEVIS[0]}.md"


def open_action(wiki):
    page = open_board(wiki)
    board_column(page, "TODO").locator(".kanban-card", has_text="Demande de devis").click()
    return page, page.locator("dialog.crm-dialog[open]")


def test_a_note_is_linked_from_the_window_shown_on_the_card_opened_and_unlinked(wiki):
    page, window = open_action(wiki)

    window.get_by_role("button", name="+ Lier une note").click()
    window.get_by_label("Rechercher une note à lier").fill("Architecture")
    window.get_by_role("button", name="Architecture").click()

    saved(wiki, FILE, "notes: ['[[Architecture]]']\n")
    expect(window.locator(".crm-action-note")).to_have_count(1)
    page.keyboard.press("Escape")
    expect(board_column(page, "TODO").locator(".kanban-badge-notes")).to_have_text("⧉ 1")

    board_column(page, "TODO").locator(".kanban-card", has_text="Demande de devis").click()
    window.get_by_role("link", name="Architecture").click()
    expect(page.locator("h1")).to_have_text("Architecture")


def test_a_linked_note_is_unlinked_with_its_cross(wiki):
    page, window = open_action(wiki)
    window.get_by_role("button", name="+ Lier une note").click()
    window.get_by_label("Rechercher une note à lier").fill("Architecture")
    window.get_by_role("button", name="Architecture").click()
    saved(wiki, FILE, "notes: ['[[Architecture]]']\n")

    window.get_by_role("button", name="Délier Architecture").click()

    saved(wiki, FILE, "notes:", present=False)

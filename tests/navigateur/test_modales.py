"""Les fenêtres (carte de Kanban, action du CRM, confirmation) se ferment d'un clic sur le fond, sans rien changer."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import open_board as open_crm
from tests.navigateur.test_tableaux import open_board as open_kanban


def click_background(page, dialog):
    box = dialog.bounding_box()
    page.mouse.click(box["x"] / 2, box["y"] / 2)  # à gauche de la fenêtre : sur le fond


def test_a_click_on_the_background_closes_a_kanban_card(wiki):
    page = open_kanban(wiki, "## À faire\n\n### Préparer la démo\n")
    page.locator(".kanban-card", has_text="Préparer la démo").click()
    dialog = page.locator("dialog.kanban-dialog[open]")
    expect(dialog).to_be_visible()

    click_background(page, dialog)

    expect(page.locator("dialog.kanban-dialog[open]")).to_have_count(0)


def test_a_click_on_the_background_closes_an_action_then_its_confirmation(wiki):
    page = open_crm(wiki)
    page.locator(".kanban-card").first.click()
    action = page.locator("dialog.crm-dialog[open]")
    expect(action).to_be_visible()

    action.get_by_role("button", name="Supprimer l'action").click()
    confirmation = page.locator("dialog.confirm[open]")
    expect(confirmation).to_be_visible()
    click_background(page, confirmation)
    expect(page.locator("dialog.confirm")).to_have_count(0)
    expect(action).to_be_visible()  # annulée : l'action est encore ouverte

    click_background(page, action)
    expect(page.locator("dialog.crm-dialog[open]")).to_have_count(0)
    expect(page.locator(".crm-board .kanban-card")).to_have_count(2)  # rien n'a été supprimé

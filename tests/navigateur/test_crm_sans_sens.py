"""CRM : le sens d'une action (IN, OUT) est facultatif : une action naît sans sens, au statut de sa colonne ; on lui
en donne un dans sa fenêtre, et un clic sur le sens choisi le retire."""

import re

from playwright.sync_api import expect

from tests.navigateur.test_crm_ajout_rapide import add_button
from tests.navigateur.test_crm_ecran import ACTIONS, TODAY, board_column, open_board, saved

PAGE = f"{ACTIONS}/{TODAY}-point-d-etape.md"


def quick_action(page, status, title):
    add_button(page, status).click()
    page.get_by_label("Titre de l'action").fill(title)
    page.get_by_label("Titre de l'action").press("Enter")
    page.get_by_label("Titre de l'action").press("Escape")


def test_a_quick_action_is_born_without_direction_and_its_card_shows_none(wiki):
    page = open_board(wiki)

    quick_action(page, "Progress", "Point d'étape")

    saved(wiki, PAGE, "statut: Progress\n")
    assert "sens:" not in wiki.fichier(PAGE)
    card = board_column(page, "Progress").locator(".kanban-card", has_text="Point d'étape")
    expect(card.locator(".crm-card-date")).to_have_text("À faire aujourd'hui")  # ni « ← IN » ni « OUT → »
    expect(card).not_to_have_class(re.compile(r"\b(in|out)\b"))


def test_a_direction_is_given_then_removed_by_clicking_it_again(wiki):
    page = open_board(wiki)
    quick_action(page, "TODO", "Point d'étape")
    board_column(page, "TODO").locator(".kanban-card", has_text="Point d'étape").click()
    out = page.get_by_role("button", name="OUT →")
    expect(out).to_have_attribute("aria-pressed", "false")

    out.click()
    saved(wiki, PAGE, "sens: OUT\n")
    expect(page.get_by_role("button", name="OUT →")).to_have_attribute("aria-pressed", "true")

    page.get_by_role("button", name="OUT →").click()
    saved(wiki, PAGE, "sens:", present=False)
    expect(page.get_by_role("button", name="OUT →")).to_have_attribute("aria-pressed", "false")

"""CRM : une action a zéro, une ou plusieurs personnes. La fenêtre de l'action les montre chacune avec son entreprise, en
donne et en retire ; la carte les dit une par ligne ; le fichier les écrit en liste."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, DEVIS, board_column, open_board, saved

FILE = f"{ACTIONS}/{DEVIS[0]}.md"
MARIE = "accueil/glossaire-metier/clients/personnes/marie-martin.md"


def open_action(wiki):
    page = open_board(wiki)
    wiki.ecrire(MARIE, "---\ntitle: Marie Martin\ntype: crm-personne\n---\n")
    page.reload()
    board_column(page, "TODO").locator(".kanban-card", has_text="Demande de devis").click()
    return page, page.locator("dialog.crm-dialog[open]")


def test_a_second_person_is_given_to_an_action_and_shown_on_its_card(wiki):
    page, window = open_action(wiki)
    expect(window.locator(".crm-action-person")).to_have_count(1)

    window.get_by_label("Ajouter une personne").select_option(label="Marie Martin · NODATA")

    saved(wiki, FILE, "personnes: ['[[jean-dupont]]', '[[marie-martin]]']\n")
    expect(window.locator(".crm-action-person")).to_have_count(2)
    page.keyboard.press("Escape")
    expect(board_column(page, "TODO").locator(".crm-card-person")).to_have_text(["Jean Dupont (NODATA)", "Marie Martin (NODATA)"])


def test_a_person_is_taken_away_from_an_action_which_keeps_the_others(wiki):
    page, window = open_action(wiki)
    window.get_by_label("Ajouter une personne").select_option(label="Marie Martin · NODATA")
    saved(wiki, FILE, "'[[marie-martin]]'")

    window.get_by_role("button", name="Retirer Jean Dupont").click()

    saved(wiki, FILE, "personnes: ['[[marie-martin]]']\n")
    assert "jean-dupont" not in wiki.fichier(FILE)


def test_an_action_is_found_in_the_sheet_of_each_of_its_persons(wiki):
    page, window = open_action(wiki)
    window.get_by_label("Ajouter une personne").select_option(label="Marie Martin · NODATA")
    saved(wiki, FILE, "'[[marie-martin]]'")
    page.keyboard.press("Escape")

    page = wiki.ouvrir("accueil/glossaire-metier/clients/personnes/marie-martin", "Marie Martin")

    expect(page.locator(".crm-action-line").first).to_contain_text("Demande de devis")

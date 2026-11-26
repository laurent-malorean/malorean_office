"""CRM : la personne d'une action est facultative : l'ajout rapide et la fenêtre proposent « Sans personne », et on peut donner ou
retirer la personne d'une action existante."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, DEVIS, TODAY, board_column, open_board, saved, with_crm
from tests.navigateur.test_crm_ajout_rapide import add_button

NONE = "— Sans personne —"


def test_a_quick_action_can_be_added_without_a_person(wiki):
    page = open_board(wiki)
    add_button(page, "TODO").click()
    page.get_by_label("Personne", exact=True).select_option(label=NONE)

    page.get_by_label("Titre de l'action").fill("Préparer la démo")
    page.get_by_label("Titre de l'action").press("Enter")

    saved(wiki, f"{ACTIONS}/{TODAY}-preparer-la-demo.md", "statut: TODO")
    assert "personnes:" not in wiki.fichier(f"{ACTIONS}/{TODAY}-preparer-la-demo.md")
    card = board_column(page, "TODO").locator(".kanban-card", has_text="Préparer la démo")
    expect(card.locator(".crm-card-person")).to_have_count(0)  # la zone reste, vide : les cartes gardent la même hauteur
    # Mesurées dans le navigateur d'un seul coup : la carte peut être redessinée entre deux mesures.
    page.wait_for_function(
        """() => {
            const cards = [...document.querySelectorAll(".kanban-card")];
            const height = (text) => cards.find((c) => c.textContent.includes(text))?.querySelector(".crm-card-persons")?.offsetHeight;
            return height("Préparer la démo") > 0 && height("Préparer la démo") === height("Demande de devis");
        }"""
    )


def test_the_quick_line_proposes_no_person_by_default(wiki):
    page = open_board(wiki)
    add_button(page, "TODO").click()

    expect(page.get_by_label("Personne", exact=True).locator("option:checked")).to_have_text(NONE)
    page.get_by_label("Titre de l'action").fill("Préparer la démo")
    page.get_by_label("Titre de l'action").press("Enter")

    saved(wiki, f"{ACTIONS}/{TODAY}-preparer-la-demo.md", "statut: TODO")
    assert "personnes:" not in wiki.fichier(f"{ACTIONS}/{TODAY}-preparer-la-demo.md")


def test_the_full_window_creates_an_action_without_a_person(wiki):
    page = open_board(wiki)
    add_button(page, "TODO").click()
    page.get_by_role("button", name="Plus de détails").click()
    expect(page.locator("dialog.crm-dialog[open] .crm-action-person")).to_have_count(0)

    page.get_by_label("Titre de l'action").fill("Sans personne")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, f"{ACTIONS}/{TODAY}-sans-personne.md", "statut: TODO")
    assert "personnes:" not in wiki.fichier(f"{ACTIONS}/{TODAY}-sans-personne.md")
    expect(board_column(page, "TODO").locator(".crm-card-title", has_text="Sans personne")).to_have_count(1)


def test_in_a_crm_without_any_person_the_window_still_creates_an_action(wiki):
    with_crm(wiki)
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")

    add_button(page, "TODO").click()
    page.get_by_label("Titre de l'action").fill("Idée en l'air")
    page.get_by_role("button", name="Enregistrer l'action").click()

    expect(board_column(page, "TODO").locator(".crm-card-title")).to_have_text(["Idée en l'air"])


def test_an_existing_action_gets_a_person_or_loses_it_from_its_window(wiki):
    page = open_board(wiki)
    board_column(page, "TODO").locator(".kanban-card", has_text="Demande de devis").click()
    window = page.locator("dialog.crm-dialog[open]")
    expect(window.locator(".crm-action-person")).to_contain_text("Jean Dupont · NODATA")

    window.get_by_role("button", name="Retirer Jean Dupont").click()
    for _ in range(50):
        if "personnes:" not in wiki.fichier(f"{ACTIONS}/{DEVIS[0]}.md"):
            break
        page.wait_for_timeout(100)
    assert "personnes:" not in wiki.fichier(f"{ACTIONS}/{DEVIS[0]}.md")
    expect(board_column(page, "TODO").locator(".kanban-card", has_text="Demande de devis").locator(".crm-card-person")).to_have_count(0)

    page.keyboard.press("Escape")  # la fenêtre reste ouverte après un enregistrement : on la ferme
    board_column(page, "TODO").locator(".kanban-card", has_text="Demande de devis").click()
    window.get_by_label("Ajouter une personne").select_option(label="Jean Dupont · NODATA")
    saved(wiki, f"{ACTIONS}/{DEVIS[0]}.md", "personnes: ['[[jean-dupont]]']")

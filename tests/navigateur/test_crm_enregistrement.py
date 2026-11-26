"""CRM : le panneau d'une action existante s'enregistre à chaque geste, comme une carte de Kanban, sans bouton
« Enregistrer » ; celui-ci ne sert plus qu'à créer une action."""

import pytest
from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, DEVIS, board_column, open_board, saved

FILE = f"{ACTIONS}/{DEVIS[0]}.md"


def open_action(wiki):
    page = open_board(wiki)
    board_column(page, "TODO").locator(".kanban-card").first.click()
    return page, page.locator("dialog.crm-dialog[open]")


def test_an_existing_action_has_no_save_button_but_a_new_one_has(wiki):
    page, panel = open_action(wiki)
    expect(panel.get_by_role("button", name="Enregistrer l'action")).to_have_count(0)
    expect(panel.get_by_role("button", name="Supprimer l'action")).to_be_visible()

    panel.get_by_role("button", name="Fermer").click()
    page.get_by_role("button", name="Ajouter une action").first.click()
    page.get_by_role("button", name="Plus de détails").click()
    expect(page.get_by_role("button", name="Enregistrer l'action")).to_be_visible()


def test_a_changed_status_is_saved_at_once_and_the_window_stays_open(wiki):
    page, panel = open_action(wiki)

    panel.get_by_label("Statut").select_option("Progress")

    saved(wiki, FILE, "statut: Progress\n")
    expect(panel).to_be_visible()
    expect(board_column(page, "Progress").locator(".crm-card-title")).to_have_text(["Demande de devis"])


def test_the_title_is_saved_on_enter_and_the_description_on_leaving_the_field(wiki):
    page, panel = open_action(wiki)

    panel.get_by_label("Titre de l'action").fill("Devis pour 3 postes")
    panel.get_by_label("Titre de l'action").press("Enter")
    saved(wiki, FILE, "title: Devis pour 3 postes\n")
    expect(panel).to_be_visible()

    panel.get_by_label("Description").fill("Trois postes, livraison en janvier.")
    panel.get_by_label("Canal").focus()  # on sort du champ
    saved(wiki, FILE, "Trois postes, livraison en janvier.")


def test_an_empty_title_is_not_saved(wiki):
    page, panel = open_action(wiki)

    panel.get_by_label("Titre de l'action").fill("")
    panel.get_by_label("Titre de l'action").press("Enter")
    panel.get_by_label("Canal").select_option("e-mail")

    saved(wiki, FILE, "canal: e-mail\n")
    assert "title: Demande de devis\n" in wiki.fichier(FILE)


def test_checklists_and_comments_are_saved_at_each_gesture_even_quick_ones(wiki):
    page, panel = open_action(wiki)

    panel.get_by_role("button", name="Ajouter une checklist").click()
    panel.get_by_label("Nom de la checklist").fill("Préparation")
    panel.get_by_label("Nom de la checklist").press("Enter")
    panel.get_by_role("button", name="Ajouter un élément").click()
    for item in ("Chiffrer", "Relire", "Envoyer"):
        panel.get_by_label("Nouvel élément").fill(item)
        panel.get_by_label("Nouvel élément").press("Enter")
    panel.get_by_label("Nouvel élément").press("Escape")
    panel.get_by_role("checkbox", name="Chiffrer").check()
    panel.get_by_role("checkbox", name="Relire").check()

    saved(wiki, FILE, "#### Liste à cocher : Préparation\n- [x] Chiffrer\n- [x] Relire\n- [ ] Envoyer")

    panel.get_by_label("Écrire un commentaire").fill("Relancé par téléphone")
    panel.get_by_role("button", name="Commenter").click()
    saved(wiki, FILE, "Relancé par téléphone")
    expect(panel).to_be_visible()


def test_a_comment_typed_but_not_added_is_added_when_the_window_closes(wiki):
    page, panel = open_action(wiki)

    panel.get_by_label("Écrire un commentaire").fill("Oublié de valider")
    page.keyboard.press("Escape")

    saved(wiki, FILE, "Oublié de valider")


def test_a_web_address_in_a_comment_is_a_clickable_link(wiki):
    page, panel = open_action(wiki)

    panel.get_by_label("Écrire un commentaire").fill("Devis sur https://exemple.fr/devis, à relire")
    panel.get_by_role("button", name="Commenter").click()

    saved(wiki, FILE, "Devis sur https://exemple.fr/devis, à relire")
    link = panel.locator(".kanban-comment-text").get_by_role("link", name="https://exemple.fr/devis")
    expect(link).to_have_attribute("href", "https://exemple.fr/devis")
    expect(link).to_have_attribute("target", "_blank")
    expect(panel.locator(".kanban-comment-text")).to_have_text("Devis sur https://exemple.fr/devis, à relire")


def test_a_deleted_action_is_not_saved_again_when_its_window_closes(wiki):
    page, panel = open_action(wiki)

    panel.get_by_label("Écrire un commentaire").fill("Ne pas garder")
    panel.get_by_role("button", name="Supprimer l'action").click()
    page.get_by_role("button", name="Supprimer", exact=True).click()

    expect(board_column(page, "TODO").locator(".kanban-card")).to_have_count(0)
    page.wait_for_timeout(500)
    assert not (wiki.racine / "exemple1" / "wiki" / FILE).exists()


# Sans service worker : les requêtes qu'il laisse passer échappent parfois à la coupure du test.
@pytest.mark.browser_context_args(service_workers="block")
def test_after_a_network_cut_the_change_is_saved_with_the_next_gesture_like_a_kanban_card(wiki):
    page, panel = open_action(wiki)
    cut = "**/api/workspaces/*/crm-action/**"
    page.route(cut, lambda route: route.abort() if route.request.method == "PUT" else route.continue_())

    panel.get_by_label("Statut").select_option("Progress")
    expect(page.locator(".toast.error").first).to_contain_text("Le changement sera enregistré au prochain geste.")

    page.unroute(cut)
    panel.get_by_label("Canal").select_option("e-mail")

    saved(wiki, FILE, "statut: Progress\n")
    saved(wiki, FILE, "canal: e-mail\n")

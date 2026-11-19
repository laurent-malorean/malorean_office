"""CRM : l'ajout rapide d'une action depuis le bas d'une colonne du Kanban, comme un Kanban : un titre, Entrée, et on
enchaîne ; la date du jour, sans sens, la personne choisie dans la liste. « Plus de détails » ouvre la fenêtre complète."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, TODAY, board_column, open_board, saved, with_crm

MARIE = "accueil/glossaire-metier/clients/personnes/marie-martin.md"


def add_button(page, status):
    return board_column(page, status).get_by_role("button", name="Ajouter une action")


def test_a_title_and_enter_create_an_action_and_the_field_stays_open_for_the_next(wiki):
    page = open_board(wiki)
    add_button(page, "WaitingFor").click()
    title = page.get_by_label("Titre de l'action")
    page.get_by_label("Personne", exact=True).select_option(label="Jean Dupont · NODATA")

    title.fill("Relance par e-mail")
    title.press("Enter")

    saved(wiki, f"{ACTIONS}/{TODAY}-relance-par-e-mail.md", "personne: '[[jean-dupont]]'\nstatut: WaitingFor\n")
    expect(board_column(page, "WaitingFor").locator(".crm-card-title")).to_have_text(["Relance par e-mail"])
    expect(title).to_have_value("")
    expect(title).to_be_focused()
    title.fill("Envoyer le devis")
    title.press("Enter")
    expect(board_column(page, "WaitingFor").locator(".crm-card-title")).to_have_count(2)


def test_the_person_is_chosen_in_the_list_and_remembered_for_the_next_action(wiki):
    page = open_board(wiki)
    wiki.ecrire(MARIE, "---\ntitle: Marie Martin\ntype: crm-personne\n---\n")
    page.reload()
    add_button(page, "TODO").click()
    title = page.get_by_label("Titre de l'action")

    page.get_by_label("Personne", exact=True).select_option(label="Marie Martin · NODATA")
    title.fill("Appeler Marie")
    title.press("Enter")
    saved(wiki, f"{ACTIONS}/{TODAY}-appeler-marie.md", "personne: '[[marie-martin]]'")

    title.fill("La relancer")
    title.press("Enter")
    saved(wiki, f"{ACTIONS}/{TODAY}-la-relancer.md", "personne: '[[marie-martin]]'")


def test_escape_closes_the_quick_field_and_an_empty_title_creates_nothing(wiki):
    page = open_board(wiki)
    add_button(page, "TODO").click()
    title = page.get_by_label("Titre de l'action")

    title.press("Enter")
    expect(board_column(page, "TODO").locator(".crm-card-title")).to_have_count(1)  # la sienne seulement
    title.press("Escape")

    expect(page.get_by_label("Titre de l'action")).to_have_count(0)


def test_more_details_opens_the_full_window_with_the_title_and_the_person(wiki):
    page = open_board(wiki)
    add_button(page, "Progress").click()
    page.get_by_label("Personne", exact=True).select_option(label="Jean Dupont · NODATA")
    page.get_by_label("Titre de l'action").fill("Préparer la démo")

    page.get_by_role("button", name="Plus de détails").click()

    window = page.locator("dialog.crm-dialog[open]")
    expect(window.get_by_label("Titre de l'action")).to_have_value("Préparer la démo")
    expect(window.get_by_label("Statut")).to_have_value("Progress")
    expect(window.get_by_label("Personne", exact=True).locator("option:checked")).to_have_text("Jean Dupont · NODATA")


def test_without_any_person_the_button_opens_the_full_window(wiki):
    with_crm(wiki)
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")

    add_button(page, "TODO").click()

    expect(page.locator("dialog.crm-dialog[open]")).to_be_visible()


def test_a_quick_action_takes_the_filtered_project_when_there_is_exactly_one(wiki):
    from tests.navigateur.test_crm_projets import SITE, THREE, open_crm

    page = open_crm(wiki, [SITE], THREE, tab="Kanban")
    page.locator(".crm-project-filter").get_by_role("button", name="Refonte du site").click()
    todo = page.locator(".crm-board .kanban-column").first

    todo.get_by_role("button", name="Ajouter une action").click()
    page.get_by_label("Titre de l'action").fill("Préparer la démo")
    page.get_by_label("Titre de l'action").press("Enter")

    saved(wiki, f"{ACTIONS}/{TODAY}-preparer-la-demo.md", "projet: '[[refonte-du-site]]'")

"""CRM : les étapes du Kanban, des colonnes à soi entre TODO et Done : on les ajoute, les renomme au clic, les retire (leurs actions
repartent en TODO) et on les glisse ; TODO, Done et Cancel sont fixes."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, CRM, board_column, open_jean, saved

ACTIONS_IN_STEPS = (
    ("a", "En route", "OUT", "Progress", "2026-10-01"),
    ("b", "On attend", "OUT", "WaitingFor", "2026-10-02"),
    ("c", "À faire", "OUT", "TODO", "2026-10-03"),
)


def open_clients(wiki, *actions):
    open_jean(wiki, *actions)
    return wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")


def titles(page):
    return page.locator(".crm-board .kanban-column-title")


def test_the_board_starts_with_the_default_steps_and_only_the_steps_can_be_changed(wiki):
    page = open_clients(wiki, *ACTIONS_IN_STEPS)

    expect(titles(page)).to_have_text(["TODO", "Progress", "WaitingFor", "Done", "Cancel"])
    expect(page.get_by_role("button", name="Supprimer l'étape Progress")).to_have_count(1)
    expect(page.get_by_role("button", name="Supprimer l'étape TODO")).to_have_count(0)
    expect(page.get_by_role("button", name="Supprimer l'étape Done")).to_have_count(0)
    board_column(page, "Done").locator(".kanban-column-title").click()  # une colonne fixe ne se renomme pas
    expect(page.locator(".crm-board input.kanban-column-input")).to_have_count(0)


def test_a_step_is_added_between_the_last_step_and_done(wiki):
    page = open_clients(wiki, *ACTIONS_IN_STEPS)

    page.get_by_role("button", name="Ajouter une étape").click()
    page.get_by_label("Nom de l'étape").fill("Devis envoyé")
    page.get_by_label("Nom de l'étape").press("Enter")

    expect(titles(page)).to_have_text(["TODO", "Progress", "WaitingFor", "Devis envoyé", "Done", "Cancel"])
    saved(wiki, CRM, "etapes: [Progress, WaitingFor, Devis envoyé]")


def test_a_step_is_renamed_by_clicking_its_title_and_its_actions_follow(wiki):
    page = open_clients(wiki, *ACTIONS_IN_STEPS)

    board_column(page, "Progress").locator(".kanban-column-title").click()
    page.locator(".crm-board input.kanban-column-input").fill("En cours")
    page.locator(".crm-board input.kanban-column-input").press("Enter")

    expect(titles(page)).to_have_text(["TODO", "En cours", "WaitingFor", "Done", "Cancel"])
    expect(board_column(page, "En cours").locator(".crm-card-title")).to_have_text(["En route"])
    saved(wiki, f"{ACTIONS}/a.md", "statut: En cours")


def test_removing_a_step_asks_first_and_sends_its_actions_back_to_todo(wiki):
    page = open_clients(wiki, *ACTIONS_IN_STEPS)

    page.get_by_role("button", name="Supprimer l'étape Progress").click()
    dialog = page.locator("dialog.confirm")
    expect(dialog).to_contain_text("1 action")
    dialog.get_by_role("button", name="Supprimer").click()

    expect(titles(page)).to_have_text(["TODO", "WaitingFor", "Done", "Cancel"])
    expect(board_column(page, "TODO").locator(".crm-card-title")).to_have_text(["En route", "À faire"])
    saved(wiki, f"{ACTIONS}/a.md", "statut: TODO")


def test_removing_an_empty_step_does_not_ask(wiki):
    page = open_clients(wiki, ("c", "À faire", "OUT", "TODO", "2026-10-03"))

    page.get_by_role("button", name="Supprimer l'étape WaitingFor").click()

    expect(titles(page)).to_have_text(["TODO", "Progress", "Done", "Cancel"])


def test_a_step_is_moved_by_dragging_its_title(wiki):
    page = open_clients(wiki, *ACTIONS_IN_STEPS)

    board_column(page, "WaitingFor").locator(".kanban-column-header").drag_to(board_column(page, "Progress").locator(".kanban-column-header"), target_position={"x": 5, "y": 5})

    expect(titles(page)).to_have_text(["TODO", "WaitingFor", "Progress", "Done", "Cancel"])
    saved(wiki, CRM, "etapes: [WaitingFor, Progress]")


def test_an_action_dragged_into_a_new_step_takes_its_status_and_the_banner_counts_every_step_as_in_progress(wiki):
    page = open_clients(wiki, *ACTIONS_IN_STEPS)
    page.set_viewport_size({"width": 2200, "height": 900})  # six colonnes : sans cela le tableau défile en plein glissement
    page.get_by_role("button", name="Ajouter une étape").click()
    page.get_by_label("Nom de l'étape").fill("Devis envoyé")
    page.get_by_label("Nom de l'étape").press("Enter")
    expect(titles(page)).to_have_text(["TODO", "Progress", "WaitingFor", "Devis envoyé", "Done", "Cancel"])
    saved(wiki, CRM, "etapes: [Progress, WaitingFor, Devis envoyé]")
    page.wait_for_timeout(800)  # l'écran se met à jour de lui-même quand la page du CRM change : pas en plein glissement

    board_column(page, "TODO").locator(".kanban-card", has_text="À faire").drag_to(board_column(page, "Devis envoyé").locator(".kanban-column-header"))

    saved(wiki, f"{ACTIONS}/c.md", "statut: Devis envoyé")
    expect(page.locator(".crm-open-count")).to_have_text(["0 action à faire", "3 actions en cours · 3 en retard"])  # Progress, WaitingFor, Devis envoyé (leurs dates sont passées)


def test_the_status_list_of_an_action_window_offers_the_steps_of_the_crm(wiki):
    page = open_clients(wiki, *ACTIONS_IN_STEPS)
    page.get_by_role("button", name="Ajouter une étape").click()
    page.get_by_label("Nom de l'étape").fill("Devis envoyé")
    page.get_by_label("Nom de l'étape").press("Enter")
    expect(titles(page)).to_have_count(6)

    board_column(page, "TODO").locator(".kanban-card").click()

    expect(page.get_by_label("Statut").locator("option")).to_have_text(["TODO", "Progress", "WaitingFor", "Devis envoyé", "Done", "Cancel"])

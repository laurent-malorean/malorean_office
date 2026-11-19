"""CRM : l'ordre des cartes d'une colonne du Kanban se choisit à la main (glisser une carte à sa place) ; il passe avant
l'ordre par date et se garde dans la page de l'action (son rang)."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import ACTIONS, board_column, open_jean, saved

THREE = (
    ("a", "Première", "OUT", "TODO", "2026-10-01"),
    ("b", "Deuxième", "OUT", "TODO", "2026-10-02"),
    ("c", "Troisième", "OUT", "TODO", "2026-10-03"),
)


def open_clients(wiki, *actions):
    open_jean(wiki, *actions)
    return wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")


def ranked(wiki, name, rank):
    """Attend que la page de l'action porte ce rang (écrit « rang: 1 » ou « rang: '1' » selon l'en-tête)."""
    for _ in range(50):
        if any(f"rang: {form}\n" in wiki.fichier(f"{ACTIONS}/{name}.md") for form in (rank, f"'{rank}'")):
            return
        wiki.page.wait_for_timeout(100)
    assert f"rang: {rank}" in wiki.fichier(f"{ACTIONS}/{name}.md")


def titles(page, status):
    return board_column(page, status).locator(".crm-card-title")


def test_by_default_a_column_is_ordered_by_date(wiki):
    page = open_clients(wiki, *THREE)

    expect(titles(page, "TODO")).to_have_text(["Première", "Deuxième", "Troisième"])


def test_a_card_dropped_above_another_takes_its_place_and_the_order_is_kept(wiki):
    page = open_clients(wiki, *THREE)

    board_column(page, "TODO").locator(".kanban-card", has_text="Troisième").drag_to(
        board_column(page, "TODO").locator(".kanban-card", has_text="Première"), target_position={"x": 20, "y": 3})

    expect(titles(page, "TODO")).to_have_text(["Troisième", "Première", "Deuxième"])
    ranked(wiki, "c", 1)
    ranked(wiki, "a", 2)
    ranked(wiki, "b", 3)
    page.reload()
    expect(titles(page, "TODO")).to_have_text(["Troisième", "Première", "Deuxième"])


def test_a_card_dropped_in_another_column_takes_its_status_and_the_place_where_it_was_dropped(wiki):
    page = open_clients(wiki, *THREE, ("d", "Déjà là", "OUT", "Progress", "2026-10-05"), ("e", "Aussi là", "OUT", "Progress", "2026-10-06"))

    board_column(page, "TODO").locator(".kanban-card", has_text="Première").drag_to(
        board_column(page, "Progress").locator(".kanban-card", has_text="Aussi là"), target_position={"x": 20, "y": 3})

    expect(titles(page, "Progress")).to_have_text(["Déjà là", "Première", "Aussi là"])
    expect(titles(page, "TODO")).to_have_text(["Deuxième", "Troisième"])
    saved(wiki, f"{ACTIONS}/a.md", "statut: Progress")


def test_a_card_dropped_below_the_others_goes_last(wiki):
    page = open_clients(wiki, *THREE)

    board_column(page, "TODO").locator(".kanban-card", has_text="Première").drag_to(
        board_column(page, "TODO").locator(".kanban-column-header"))

    expect(titles(page, "TODO")).to_have_text(["Deuxième", "Troisième", "Première"])


def test_changing_the_status_from_the_window_forgets_the_hand_made_place(wiki):
    page = open_clients(wiki, *THREE)
    board_column(page, "TODO").locator(".kanban-card", has_text="Troisième").drag_to(
        board_column(page, "TODO").locator(".kanban-card", has_text="Première"), target_position={"x": 20, "y": 3})
    ranked(wiki, "c", 1)

    board_column(page, "TODO").locator(".kanban-card", has_text="Troisième").click()
    page.get_by_label("Statut").select_option("Progress")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, f"{ACTIONS}/c.md", "rang:", present=False)

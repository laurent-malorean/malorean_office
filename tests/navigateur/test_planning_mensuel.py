"""Planning mensuel : la commande « /task_monthly » crée la page d'un mois, en colonnes."""

from playwright.sync_api import expect


def commande(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".blocks-end")
    page.keyboard.type("/task_monthly")
    page.keyboard.press("Enter")
    return page


def test_task_monthly_creates_the_page_of_the_chosen_month(wiki):
    page = commande(wiki)

    page.get_by_label("Mois du planning").fill("2026-11")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("2026-11. Task")
    expect(page.locator(".block-column-title", has_text="Début mois")).to_be_visible()
    expect(page.locator(".block-column-title", has_text="Vendredi")).to_have_count(5)
    expect(page.get_by_role("heading", name="Week 1 : 2 nov. – 6 nov.")).to_be_visible()


def test_the_month_to_come_is_proposed_by_default(wiki):
    page = commande(wiki)

    value = page.get_by_label("Mois du planning").input_value()
    assert len(value) == 7 and value[4] == "-"

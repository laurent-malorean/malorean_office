"""Corbeille : supprimer pour de bon une page, ou plusieurs à la fois, après confirmation."""

from playwright.sync_api import expect


def to_trash(wiki, *pages):
    """Met les pages à la corbeille par le bouton de la page, puis ouvre la corbeille."""
    for chemin, titre in pages:
        page = wiki.ouvrir(chemin, titre)
        page.click("#delete-button")
        expect(page.locator("h1")).to_have_text("Accueil")  # mise à la corbeille faite : retour à la page principale
        expect(page.locator(".tree-link", has_text=titre)).to_have_count(0)
    page.click("#trash-link")
    expect(page.locator("h1")).to_have_text("Corbeille")
    return page


def test_a_page_is_deleted_for_good_after_confirmation(wiki):
    page = to_trash(wiki, ("accueil/architecture", "Architecture"))
    item = page.locator(".trash-item", has_text="Architecture")

    item.locator(".trash-delete").click()
    dialog = page.locator("dialog.confirm[open]")
    expect(dialog).to_contain_text("Architecture")
    expect(dialog).to_contain_text("définitivement")
    dialog.get_by_role("button", name="Annuler").click()
    expect(page.locator("dialog.confirm[open]")).to_have_count(0)
    expect(item).to_be_visible()

    item.locator(".trash-delete").click()
    page.locator("dialog.confirm[open]").get_by_role("button", name="Supprimer définitivement").click()

    expect(page.locator(".empty")).to_have_text("La corbeille est vide.")
    assert not any((wiki.racine / "exemple1" / "wiki" / ".corbeille").iterdir())


def test_several_pages_are_selected_and_deleted_at_once(wiki):
    page = to_trash(wiki, ("accueil/architecture", "Architecture"), ("accueil/listes", "Listes"), ("accueil/callouts", "Callouts"))
    all_pages = page.get_by_role("checkbox", name="Tout sélectionner")
    bulk = page.locator(".trash-bulk-delete")
    expect(bulk).to_be_disabled()

    all_pages.check()
    expect(page.locator(".trash-item input[type=checkbox]:checked")).to_have_count(3)
    expect(bulk).to_have_text("Supprimer la sélection (3)")
    all_pages.uncheck()
    expect(page.locator(".trash-item input[type=checkbox]:checked")).to_have_count(0)

    page.get_by_role("checkbox", name="Sélectionner Architecture").check()
    page.get_by_role("checkbox", name="Sélectionner Callouts").check()
    expect(all_pages).not_to_be_checked()
    assert all_pages.evaluate("box => box.indeterminate")
    bulk.click()
    dialog = page.locator("dialog.confirm[open]")
    expect(dialog).to_contain_text("2 pages")
    dialog.get_by_role("button", name="Supprimer définitivement").click()

    expect(page.locator(".trash-title")).to_have_text(["Listes"])
    expect(bulk).to_be_disabled()

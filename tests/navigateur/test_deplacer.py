"""Déplacer une page sous une autre depuis l'interface."""

from playwright.sync_api import expect


def test_move_a_page_under_another_one(wiki):
    page = wiki.ouvrir("accueil/listes", "Listes")

    page.click("#move-button")
    page.fill(".move-picker input", "glossaire")
    page.locator(".move-picker .move-option", has_text="Glossaire métier").click()

    expect(page.locator("h1")).to_have_text("Listes")
    expect(page).to_have_url(f"{wiki.base}/#/exemple1/accueil/glossaire-metier/listes")
    assert (wiki.racine / "exemple1/wiki/accueil/glossaire-metier/listes.md").is_file()
    assert wiki.corps("accueil/glossaire-metier.md").rstrip().endswith("[Listes](glossaire-metier/listes.md)")
    expect(page.locator(".tree-link", has_text="Listes")).to_have_count(1)


def test_a_page_cannot_be_moved_under_itself_or_its_subpages(wiki):
    page = wiki.ouvrir("accueil/architecture", "Architecture")

    page.click("#move-button")
    options = page.locator(".move-picker .move-option")

    expect(options.first).to_be_visible()
    for title in ("Architecture", "API", "Routes"):
        expect(options.filter(has_text=title)).to_have_count(0)


def test_the_destinations_do_not_need_the_whole_tree(wiki):
    """Sur un gros wiki, l'arborescence complète n'est plus chargée : les pages sont cherchées par titre."""
    wiki.page.route("**/tree", lambda route: route.abort())
    wiki.page.route("**/tree?*", lambda route: route.fulfill(json={"id": "accueil", "title": "Accueil", "has_children": False, "children": []}))
    page = wiki.ouvrir("accueil/listes", "Listes")

    page.click("#move-button")
    page.fill(".move-picker input", "persist")

    expect(page.locator(".move-picker .move-option")).to_have_count(1)
    expect(page.locator(".move-picker .move-option")).to_contain_text("Persistance")


def test_the_main_page_cannot_be_moved(wiki):
    page = wiki.ouvrir("accueil", "Accueil")

    expect(page.locator("#move-button")).to_be_hidden()


def test_escape_closes_the_choice(wiki):
    page = wiki.ouvrir("accueil/listes", "Listes")

    page.click("#move-button")
    page.keyboard.press("Escape")

    expect(page.locator(".move-picker")).to_be_hidden()

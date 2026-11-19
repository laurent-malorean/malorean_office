"""Menu « Outils » de la barre latérale : passer du wiki au MindMapping du workspace, et revenir."""

from playwright.sync_api import expect


def test_go_from_the_wiki_to_the_mindmapping_and_back(wiki):
    carte = wiki.racine / "exemple1/mindmapping/exemple1.md"
    carte.parent.mkdir(parents=True, exist_ok=True)
    carte.write_text("---\ntitle: Carte\n---\nUne idée centrale.\n", encoding="utf-8")
    page = wiki.ouvrir("accueil", "Accueil")
    tools = page.get_by_role("navigation", name="Outils")
    expect(tools.get_by_role("link")).to_have_text(["Wiki", "MindMapping"])
    expect(tools.get_by_role("link", name="Wiki")).to_have_class("tool-link current")

    tools.get_by_role("link", name="MindMapping").click()

    expect(page.locator("h1")).to_have_text("Carte")
    expect(page.locator(".blocks")).to_have_text("Une idée centrale.")
    expect(page.locator(".breadcrumb .current")).to_have_text("MindMapping")
    expect(tools.get_by_role("link", name="MindMapping")).to_have_class("tool-link current")
    expect(page.locator("#edit-button")).to_be_hidden()

    tools.get_by_role("link", name="Wiki").click()

    expect(page.locator("h1")).to_have_text("Accueil")


def test_a_workspace_without_mindmapping_page_shows_it_empty(wiki):
    page = wiki.ouvrir("accueil", "Accueil")

    page.get_by_role("navigation", name="Outils").get_by_role("link", name="MindMapping").click()

    expect(page.locator("h1")).to_have_text("MindMapping")
    expect(page.locator(".empty")).to_contain_text("exemple1/mindmapping/exemple1.md")

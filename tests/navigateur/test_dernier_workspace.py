"""Le wiki ouvert sans workspace dans son adresse revient au dernier workspace ouvert sur l'appareil ; la première fois, le
premier par ordre alphabétique."""

from playwright.sync_api import expect


def test_the_wiki_opens_on_the_first_workspace_the_first_time(wiki):
    wiki.page.goto(f"{wiki.base}/#/")

    expect(wiki.page).to_have_url(f"{wiki.base}/#/exemple1/accueil")


def test_the_wiki_opens_again_on_the_last_workspace_opened(wiki):
    page = wiki.page
    page.goto(f"{wiki.base}/#/exemple2")
    expect(page.locator("#workspace-name")).to_have_text("exemple2")

    page.goto(f"{wiki.base}/#/")

    expect(page).to_have_url(f"{wiki.base}/#/exemple2/notes")
    expect(page.locator("h1")).to_have_text("Notes personnelles")

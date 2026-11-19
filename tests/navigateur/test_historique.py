"""Historique d'une page : voir ses versions, en ouvrir une, la restaurer."""

from playwright.sync_api import expect

from wiki.infrastructure.git_history import GitHistory

PAGE = "accueil/glossaire-metier.md"
ENTETE = "---\ntitle: Glossaire métier\n---\n"


def deux_versions(wiki):
    history = GitHistory(wiki.racine)
    wiki.ecrire(PAGE, ENTETE + "Première version du texte.\n")
    history.record("exemple1", "laurent", "Première")
    wiki.ecrire(PAGE, ENTETE + "Texte réécrit par une IA.\n")
    history.record("exemple1", "clé chatgpt", "Réécriture")


def test_see_versions_open_an_old_one_and_restore_it(wiki):
    deux_versions(wiki)
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click("#history-button")
    versions = page.locator(".history-list .history-item")
    expect(versions.first).to_contain_text("clé chatgpt")
    expect(page.locator(".history-list")).to_contain_text("laurent")

    page.locator(".history-item", has_text="laurent").click()
    expect(page.locator(".old-version-banner")).to_contain_text("laurent")
    expect(page.locator("#content")).to_contain_text("Première version du texte.")
    expect(page.locator(".block-textarea")).to_have_count(0)

    page.click(".old-version-banner >> text=Restaurer cette version")
    dialog = page.locator("dialog.confirm")
    expect(dialog).to_contain_text("Voulez-vous restaurer cette version ?")
    ok = dialog.get_by_role("button", name="OK")
    expect(ok).to_be_disabled()
    dialog.get_by_role("textbox").fill("OU")
    expect(ok).to_be_disabled()
    dialog.get_by_role("textbox").fill("OUI")
    ok.click()
    expect(page.locator(".blocks")).to_contain_text("Première version du texte.")
    expect(page.locator(".old-version-banner")).to_have_count(0)
    assert wiki.fichier(PAGE) == ENTETE + "Première version du texte.\n"


def test_cancelling_the_restore_confirmation_changes_nothing(wiki):
    deux_versions(wiki)
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click("#history-button")
    page.locator(".history-item", has_text="laurent").click()
    page.click(".old-version-banner >> text=Restaurer cette version")
    dialog = page.locator("dialog.confirm")
    dialog.get_by_role("textbox").fill("OUI")
    dialog.get_by_role("button", name="Annuler").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".old-version-banner")).to_have_count(1)
    assert wiki.fichier(PAGE) == ENTETE + "Texte réécrit par une IA.\n"


def test_back_to_the_current_page_without_restoring(wiki):
    deux_versions(wiki)
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click("#history-button")
    page.locator(".history-item", has_text="laurent").click()
    page.click(".old-version-banner >> text=Revenir à la page actuelle")

    expect(page.locator(".blocks")).to_contain_text("Texte réécrit par une IA.")
    assert wiki.fichier(PAGE) == ENTETE + "Texte réécrit par une IA.\n"

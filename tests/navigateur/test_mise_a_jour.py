"""Une page modifiée ailleurs (API, IA, Obsidian, à la main) se met à jour dans le navigateur, sans recharger."""

from playwright.sync_api import expect

PAGE = "accueil/glossaire-metier.md"
ENTETE = "---\ntitle: Glossaire métier\n---\n"


def test_the_open_page_updates_when_its_file_changes(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.wait_for_timeout(800)  # connexion établie

    wiki.ecrire(PAGE, ENTETE + "Texte écrit par une IA.\n")

    expect(page.locator(".blocks")).to_contain_text("Texte écrit par une IA.", timeout=8000)


def test_while_editing_a_banner_offers_to_reload_instead(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.wait_for_timeout(800)
    wiki.bloc(0).click()
    expect(page.locator(".block-textarea")).to_be_visible()

    wiki.ecrire(PAGE, ENTETE + "Changé ailleurs.\n")

    banner = page.locator(".page-changed")
    expect(banner).to_contain_text("modifiée ailleurs", timeout=8000)
    expect(page.locator(".block-textarea")).to_be_visible()  # la saisie n'est pas perdue
    page.keyboard.press("Escape")
    banner.locator("button").click()
    expect(page.locator(".blocks")).to_contain_text("Changé ailleurs.")
    expect(banner).to_have_count(0)


def test_an_open_markdown_editor_is_not_closed_even_without_changes(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.wait_for_timeout(800)
    page.click("#edit-button")
    expect(page.locator(".source-textarea")).to_be_visible()

    wiki.ecrire(PAGE, ENTETE + "Changé ailleurs.\n")

    expect(page.locator(".page-changed")).to_contain_text("modifiée ailleurs", timeout=8000)
    expect(page.locator(".source-textarea")).to_be_visible()


def test_changes_to_other_pages_do_not_reload_this_one(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.wait_for_timeout(800)
    wiki.bloc(0).click()

    wiki.ecrire("accueil/listes.md", "---\ntitle: Listes\n---\nAutre page.\n")
    page.wait_for_timeout(2500)

    expect(page.locator(".page-changed")).to_have_count(0)
    expect(page.locator(".block-textarea")).to_be_visible()


def test_my_own_saves_do_not_show_the_banner(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.wait_for_timeout(800)

    page.click(".blocks-end")
    page.keyboard.type("Ma propre saisie.")
    page.keyboard.press("Enter")  # enregistre et ouvre le bloc suivant
    expect(page.locator(".block-textarea")).to_be_visible()
    page.wait_for_timeout(2500)

    expect(page.locator(".page-changed")).to_have_count(0)
    assert "Ma propre saisie." in wiki.fichier(PAGE)


def test_after_a_refused_connection_the_updates_come_back(wiki):
    """Le wiki redémarre, ou refuse un instant la connexion : la mise à jour en direct se rebranche d'elle-même."""
    refused = []

    def first_refused(route):
        if not refused:
            refused.append(1)
            route.fulfill(status=503, body="")
        else:
            route.continue_()

    wiki.page.route("**/events", first_refused)
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.wait_for_timeout(2500)  # refusée, puis rebranchée

    wiki.ecrire(PAGE, ENTETE + "Écrit après la coupure.\n")

    expect(page.locator(".blocks")).to_contain_text("Écrit après la coupure.", timeout=8000)

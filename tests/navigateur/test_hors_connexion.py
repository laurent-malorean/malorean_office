"""Pages hors connexion : choisir des pages à garder sur l'appareil, les retrouver sous l'arbre, les lire sans réseau
(en lecture seule), changer de workspace sans réseau, tout mettre à jour, retirer une page ; la déconnexion efface tout."""

from playwright.sync_api import expect

from tests.navigateur.conftest import LOGIN, PASSWORD


def garder(wiki, chemin, titre):
    page = wiki.ouvrir(chemin, titre)
    page.get_by_role("button", name="Mettre hors connexion").click()
    expect(page.locator("#offline-list")).to_contain_text(titre)
    return page


def mettre_a_jour(page):
    page.get_by_role("button", name="Mettre à jour les pages hors connexion").click()
    expect(page.locator(".toast", has_text="mise")).to_be_visible()


def couper_le_reseau(page):
    """Le wiki doit pouvoir s'ouvrir sans réseau : on attend que le navigateur l'ait gardé, puis on coupe."""
    page.evaluate("navigator.serviceWorker.ready.then(() => true)")
    page.context.set_offline(True)


def test_a_page_put_offline_appears_under_the_tree_then_can_be_removed(wiki):
    page = garder(wiki, "accueil/listes", "Listes")
    expect(page.get_by_role("button", name="Retirer du hors connexion")).to_be_visible()

    page.reload()  # gardée sur l'appareil, pas seulement le temps de la visite
    expect(page.locator("#offline-list")).to_contain_text("Listes")

    page.get_by_role("button", name="Retirer Listes du hors connexion").click()
    expect(page.locator("#offline-list .offline-item")).to_have_count(0)
    expect(page.get_by_role("button", name="Mettre hors connexion")).to_be_visible()


def test_the_main_page_a_board_or_a_map_are_not_offered(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    expect(page.locator("#offline-button")).to_be_hidden()


def test_a_page_opened_from_the_offline_list_is_its_read_only_copy(wiki):
    page = garder(wiki, "accueil/listes", "Listes")
    wiki.ouvrir("accueil", "Accueil")

    page.locator("#offline-list a", has_text="Listes").click()

    expect(page.locator(".offline-banner")).to_contain_text("Copie hors connexion")
    expect(page.locator("h1")).to_have_text("Listes")
    expect(page.locator("#content")).to_contain_text("Première puce")
    expect(page.locator("h1")).not_to_have_attribute("contenteditable", "plaintext-only")
    expect(page.locator("#edit-button")).to_be_hidden()
    page.locator("#content").get_by_text("Première puce").click()
    expect(page.locator(".block-editing")).to_have_count(0)  # un clic n'ouvre pas de saisie
    expect(page.locator(".block-handle")).to_have_count(0)


def test_without_network_the_wiki_opens_and_shows_the_kept_pages(wiki):
    garder(wiki, "accueil/listes", "Listes")
    page = garder(wiki, "accueil/mise-en-forme", "Mise en forme")
    mettre_a_jour(page)
    couper_le_reseau(page)

    page.goto(wiki.base)

    expect(page.locator("h1")).to_have_text("Accueil")
    expect(page.locator(".offline-banner")).to_contain_text("Hors connexion")
    expect(page.locator("#tree")).to_be_hidden()
    page.locator("#offline-list a", has_text="Mise en forme").click()
    expect(page.locator("h1")).to_have_text("Mise en forme")
    # Une page gardée s'ouvre ; une page qui ne l'est pas ne mène nulle part.
    expect(page.locator(".link-offline-missing", has_text="Glossaire métier")).to_be_visible()
    page.locator("#content a", has_text="Listes").click()
    expect(page.locator("h1")).to_have_text("Listes")


def test_without_network_another_workspace_opens_on_its_main_page(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    mettre_a_jour(page)
    couper_le_reseau(page)
    page.goto(wiki.base)
    expect(page.locator("h1")).to_have_text("Accueil")

    page.click("#workspace-button")
    page.get_by_role("menuitem", name="exemple2").click()

    expect(page.locator("h1")).to_have_text("Notes personnelles")


def test_without_network_a_page_not_kept_says_so(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    mettre_a_jour(page)
    couper_le_reseau(page)

    page.goto(f"{wiki.base}/#/exemple1/accueil/callouts")

    expect(page.locator("#content")).to_contain_text("pas disponible hors connexion")


def test_updating_brings_the_latest_version_of_the_kept_pages(wiki):
    page = garder(wiki, "accueil/listes", "Listes")
    wiki.ecrire("accueil/listes.md", "---\ntitle: Listes\n---\nTexte tout neuf.\n")

    mettre_a_jour(page)
    page.locator("#offline-list a", has_text="Listes").click()

    expect(page.locator("#content")).to_contain_text("Texte tout neuf.")


def test_logging_out_erases_the_offline_pages(wiki):
    page = garder(wiki, "accueil/listes", "Listes")

    page.click("#logout-button")
    page.fill("#login-name", LOGIN)
    page.fill("#login-password", PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page.locator("#login-screen")).to_be_hidden()
    expect(page.locator("#offline-list .offline-item")).to_have_count(0)

"""Une page modifiée ailleurs (IA, Obsidian, autre onglet) pendant qu'on la modifie : rien de ce qu'on a saisi n'est
perdu. La modification est refaite sur la nouvelle version ; si le même bloc a changé ailleurs, le texte saisi est
gardé à côté de lui."""

from playwright.sync_api import expect

PAGE = "accueil/glossaire-metier.md"
ENTETE = "---\ntitle: Glossaire métier\n---\n"
DEPART = "Premier bloc.\n\nDeuxième bloc.\n"


def ouvrir(wiki):
    wiki.ecrire(PAGE, ENTETE + DEPART)
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.wait_for_timeout(800)  # mise à jour en direct branchée
    return page


def saisir(page, wiki, position, texte):
    wiki.bloc(position).click()
    page.locator(".block-textarea").fill(texte)


def corps_attendu(wiki, *morceaux):
    for _ in range(50):
        corps = wiki.corps(PAGE)
        if all(m in corps for m in morceaux):
            return corps
        wiki.page.wait_for_timeout(100)
    return wiki.corps(PAGE)


def test_a_block_typed_while_another_block_changed_elsewhere_is_saved_with_that_change(wiki):
    page = ouvrir(wiki)
    saisir(page, wiki, 0, "Premier bloc, corrigé.")
    wiki.ecrire(PAGE, ENTETE + "Premier bloc.\n\nDeuxième bloc.\n\nAjouté par une IA.\n")
    expect(page.locator(".page-changed")).to_be_visible(timeout=8000)

    page.keyboard.press("Enter")

    corps = corps_attendu(wiki, "Premier bloc, corrigé.", "Ajouté par une IA.")
    assert corps.startswith("Premier bloc, corrigé.\n\nDeuxième bloc.\n\nAjouté par une IA.")


def test_a_block_changed_elsewhere_keeps_both_texts(wiki):
    page = ouvrir(wiki)
    saisir(page, wiki, 0, "Ma version du premier bloc.")
    wiki.ecrire(PAGE, ENTETE + "Leur version du premier bloc.\n\nDeuxième bloc.\n")
    expect(page.locator(".page-changed")).to_be_visible(timeout=8000)

    page.keyboard.press("Enter")

    corps = corps_attendu(wiki, "Ma version du premier bloc.", "Leur version du premier bloc.")
    assert "Ma version du premier bloc." in corps and "Leur version du premier bloc." in corps
    expect(page.locator(".toast")).to_contain_text("changé ailleurs")


def test_a_new_block_is_added_even_if_the_page_changed_elsewhere(wiki):
    page = ouvrir(wiki)
    page.click(".blocks-end")
    page.keyboard.type("Mon nouveau bloc.")
    wiki.ecrire(PAGE, ENTETE + "Ajouté avant par une IA.\n\n" + DEPART)
    expect(page.locator(".page-changed")).to_be_visible(timeout=8000)

    page.keyboard.press("Enter")

    corps = corps_attendu(wiki, "Mon nouveau bloc.")
    assert corps.startswith("Ajouté avant par une IA.\n\nPremier bloc.\n\nDeuxième bloc.\n\nMon nouveau bloc.")


def test_a_title_typed_while_the_page_changed_elsewhere_is_saved(wiki):
    page = ouvrir(wiki)
    title = page.locator("h1")
    title.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("Lexique")
    wiki.ecrire(PAGE, ENTETE + DEPART + "\nAjouté par une IA.\n")
    page.wait_for_timeout(1500)

    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Lexique")
    for _ in range(50):
        if "title: Lexique" in wiki.fichier(PAGE):
            break
        page.wait_for_timeout(100)
    assert "title: Lexique" in wiki.fichier(PAGE) and "Ajouté par une IA." in wiki.fichier(PAGE)

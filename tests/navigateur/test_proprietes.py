"""Propriétés d'une page, comme dans Obsidian."""

from playwright.sync_api import expect

PAGE = "accueil/glossaire-metier.md"


def avec_entete(wiki, entete: str) -> None:
    corps = wiki.corps(PAGE)
    wiki.ecrire(PAGE, f"---\ntitle: Glossaire métier\n{entete}---\n{corps}")


def test_add_a_property_from_a_page_without_any(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".property-add")
    page.fill("[aria-label='Nom de la propriété']", "source")
    page.keyboard.press("Enter")
    page.keyboard.type("https://exemple.org/glossaire")
    page.keyboard.press("Enter")

    expect(page.locator(".property[data-name='source'] a")).to_have_attribute("href", "https://exemple.org/glossaire")
    assert wiki.fichier(PAGE).startswith("---\ntitle: Glossaire métier\nsource: https://exemple.org/glossaire\n---\n")


def test_change_then_remove_a_property(wiki):
    avec_entete(wiki, "auteur: Laurent\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".property[data-name='auteur'] .property-value")
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("Laurent D.")
    page.keyboard.press("Enter")
    expect(page.locator(".property[data-name='auteur'] .property-value")).to_have_text("Laurent D.")
    assert "auteur: Laurent D.\n" in wiki.fichier(PAGE)

    page.locator(".property[data-name='auteur']").hover()
    page.click(".property[data-name='auteur'] .property-remove")
    expect(page.locator(".property[data-name='auteur']")).to_have_count(0)
    assert "auteur" not in wiki.fichier(PAGE)


def test_obsidian_properties_that_are_not_text_are_shown_and_kept(wiki):
    avec_entete(wiki, "tags:\n  - glossaire\n  - métier\nsource: x\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    tags = page.locator(".property[data-name='tags']")
    expect(tags).to_have_class("property read-only")
    expect(tags.locator(".property-value")).to_have_text("glossaire, métier")
    expect(tags.locator("button")).to_have_count(0)
    tags.locator(".property-value").click()
    expect(page.locator(".property-input")).to_have_count(0)

    page.click(".property[data-name='source'] .property-value")
    page.keyboard.type("y")
    page.keyboard.press("Enter")
    expect(page.locator(".property[data-name='source'] .property-value")).to_have_text("xy")
    assert "tags:\n  - glossaire\n  - métier\nsource: xy\n" in wiki.fichier(PAGE)


def test_the_title_is_not_among_the_properties_and_the_block_folds(wiki):
    avec_entete(wiki, "source: x\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    expect(page.locator(".property")).to_have_count(1)
    page.click(".properties-toggle")
    expect(page.locator(".property-list")).to_be_hidden()
    page.reload()
    expect(page.locator(".property-list")).to_be_hidden()  # choix retenu
    page.click(".properties-toggle")
    expect(page.locator(".property-list")).to_be_visible()


def test_escape_cancels_an_edit(wiki):
    avec_entete(wiki, "source: x\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    before = wiki.fichier(PAGE)

    page.click(".property[data-name='source'] .property-value")
    page.keyboard.type("zzz")
    page.keyboard.press("Escape")

    expect(page.locator(".property[data-name='source'] .property-value")).to_have_text("x")
    assert wiki.fichier(PAGE) == before


def test_the_add_button_stays_visible_on_a_page_without_properties_even_if_folded_elsewhere(wiki):
    avec_entete(wiki, "source: x\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".properties-toggle")  # replié

    wiki.ouvrir("accueil", "Accueil")

    expect(page.locator(".property-add")).to_be_visible()

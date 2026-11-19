"""Affichage téléphone : une barre de la page sur une ligne, les autres actions sous « ⋯ », la barre qui se cache
quand on descend, des titres et des marges plus petits."""

from playwright.sync_api import expect

PAGE = "accueil/glossaire-metier/livrable.md"
TITRE = "OUT00011 — Cérémonie d'ouverture — Article Proposition Marketing"
CORPS = "id: OUT00011\nStatut: en cours\n\n" + "".join(f"Paragraphe {n}, assez long pour remplir l'écran.\n\n" for n in range(60))


def ouvrir(wiki, largeur=390):
    wiki.page.set_viewport_size({"width": largeur, "height": 844})
    wiki.ecrire(PAGE, f"---\ntitle: {TITRE}\n---\n{CORPS}")
    return wiki.ouvrir("accueil/glossaire-metier/livrable", TITRE)


def test_the_page_bar_holds_on_one_line(wiki):
    page = ouvrir(wiki)

    bar = page.locator(".topbar").bounding_box()
    assert bar["height"] <= 52
    expect(page.locator(".crumb.current")).to_be_visible()
    expect(page.locator("a.crumb", has_text="Accueil")).to_be_hidden()
    expect(page.get_by_role("link", name="Page parente : Glossaire métier")).to_be_visible()
    expect(page.get_by_role("button", name="Modifier le Markdown de la page")).to_be_visible()
    expect(page.get_by_role("button", name="Historique de la page")).to_be_hidden()


def test_touching_the_title_shows_the_whole_path(wiki):
    page = ouvrir(wiki)

    page.locator(".crumb.current").click()
    expect(page.locator("a.crumb", has_text="Accueil")).to_be_visible()
    page.locator("a.crumb", has_text="Accueil").click()
    expect(page.locator("h1")).to_have_text("Accueil")


def test_the_other_actions_are_under_the_more_button_with_their_name(wiki):
    page = ouvrir(wiki)

    page.get_by_role("button", name="Autres actions de la page").click()
    history = page.get_by_role("button", name="Historique de la page")
    expect(history).to_be_visible()
    expect(history).to_contain_text("Historique de la page")
    expect(page.get_by_role("button", name="Envoyer la page dans la corbeille")).to_be_visible()
    history.click()
    expect(page.locator("#history-list")).to_be_visible()


def test_adding_a_property_is_in_the_more_menu(wiki):
    page = ouvrir(wiki)

    expect(page.get_by_text("+ Ajouter une propriété")).to_be_hidden()
    page.get_by_role("button", name="Autres actions de la page").click()
    page.get_by_role("button", name="Ajouter une propriété").click()
    expect(page.get_by_label("Nom de la propriété")).to_be_visible()


def test_the_bar_hides_when_going_down_and_comes_back_when_going_up(wiki):
    page = ouvrir(wiki)
    bar = page.locator(".topbar")

    page.mouse.wheel(0, 1500)
    expect(bar).not_to_be_in_viewport()
    page.mouse.wheel(0, -300)
    expect(bar).to_be_in_viewport(ratio=1)


def test_title_and_margins_are_smaller(wiki):
    page = ouvrir(wiki)

    assert page.locator("h1").evaluate("h => parseFloat(getComputedStyle(h).fontSize)") <= 28
    assert page.locator("h1").bounding_box()["y"] < 90


def test_single_line_breaks_are_shown_as_in_obsidian(wiki):
    page = ouvrir(wiki)

    first = page.locator(".blocks .block-paragraph").first
    assert first.inner_text() == "id: OUT00011\nStatut: en cours"


def test_a_computer_screen_keeps_its_bar(wiki):
    page = ouvrir(wiki, largeur=1200)

    expect(page.get_by_role("button", name="Autres actions de la page")).to_be_hidden()
    expect(page.get_by_role("button", name="Historique de la page")).to_be_visible()
    expect(page.locator("a.crumb", has_text="Accueil")).to_be_visible()
    expect(page.get_by_text("+ Ajouter une propriété")).to_be_visible()

"""Colonnes dans une page : des blocs côte à côte, sous le titre de leur colonne ; empilés sur un petit écran."""

from playwright.sync_api import expect

PAGE = "accueil/colonnes.md"
ENTETE = "---\ntitle: Colonnes\n---\n"
CORPS = (
    "Avant.\n\n:::colonnes\n\n::: colonne Début mois\n\n- [ ] premier\n\n- [ ] second\n\n"
    "::: colonne Fin mois\n\n- [ ] dernier\n\n:::\n\nAprès.\n"
)


def ouvrir(wiki):
    wiki.ecrire(PAGE, ENTETE + CORPS)
    return wiki.ouvrir("accueil/colonnes", "Colonnes")


def test_columns_are_side_by_side_under_their_title(wiki):
    page = ouvrir(wiki)

    columns = page.locator(".block-column")
    expect(columns).to_have_count(2)
    expect(columns.first).to_contain_text("Début mois")
    expect(columns.first).to_contain_text("second")
    expect(columns.last).to_contain_text("dernier")
    first, last = columns.first.bounding_box(), columns.last.bounding_box()
    assert abs(first["y"] - last["y"]) < 2 and first["x"] < last["x"]


def test_the_blocks_around_the_columns_stay_in_place(wiki):
    page = ouvrir(wiki)

    blocks = page.locator("#content .blocks")
    expect(blocks).to_contain_text("Avant.")
    expect(blocks).to_contain_text("Après.")
    assert page.locator(".block-columns").bounding_box()["y"] > page.get_by_text("Avant.").bounding_box()["y"]
    assert page.locator(".block-columns").bounding_box()["y"] < page.get_by_text("Après.").bounding_box()["y"]


def test_columns_are_stacked_on_a_small_screen(wiki):
    page = ouvrir(wiki)
    page.set_viewport_size({"width": 420, "height": 800})

    columns = page.locator(".block-column")
    first, last = columns.first.bounding_box(), columns.last.bounding_box()
    assert last["y"] > first["y"] + first["height"] - 2 and abs(first["x"] - last["x"]) < 2


def test_a_column_title_is_edited_like_any_block(wiki):
    page = ouvrir(wiki)

    page.locator(".block-column-title").first.click()
    editor = page.locator(".block-textarea")
    expect(editor).to_have_value("::: colonne Début mois")


def test_a_checkbox_line_inside_a_column_is_edited_in_place(wiki):
    page = ouvrir(wiki)

    page.locator(".block-column", has_text="Début mois").get_by_text("second").click()
    editor = page.locator(".block-textarea")
    expect(editor).to_have_value("- [ ] second")
    assert page.locator(".block-column", has_text="Début mois").locator(".block-textarea").count() == 1


def test_an_empty_checkbox_inside_a_column_can_be_written_in(wiki):
    wiki.ecrire(PAGE, ENTETE + ":::colonnes\n\n::: colonne Lundi\n\n- [ ]\n\n:::\n")
    page = wiki.ouvrir("accueil/colonnes", "Colonnes")

    page.locator(".block-column .block-todo").click()
    page.keyboard.type("Anglais")
    page.keyboard.press("Control+Enter")

    expect(page.locator(".block-column")).to_contain_text("Anglais")
    assert "- [ ] Anglais" in wiki.fichier(PAGE)


def test_ticking_a_checkbox_inside_a_column_saves_it(wiki):
    page = ouvrir(wiki)

    page.locator(".block-column", has_text="Fin mois").get_by_role("checkbox").click()

    page.wait_for_timeout(500)
    assert "- [x] dernier" in wiki.fichier(PAGE)

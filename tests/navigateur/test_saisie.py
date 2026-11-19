"""Saisie dans un bloc : niveaux de liste, raccourcis, liens vers une page, types de callout ; liens entrants."""

from playwright.sync_api import expect


def ouvrir_nouveau_bloc(wiki, chemin="accueil/glossaire-metier", titre="Glossaire métier"):
    page = wiki.ouvrir(chemin, titre)
    page.click(".blocks-end")
    expect(page.locator(".block-textarea")).to_be_focused()
    return page


# --- Tab et Maj+Tab dans une liste ---


def test_tab_puts_a_new_bullet_under_the_one_above(wiki):
    page = wiki.ouvrir("accueil/listes", "Listes")

    page.locator(".block-list > [data-block]").first.click()
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("- ")
    page.keyboard.type("Sous-puce")
    page.keyboard.press("Tab")
    expect(page.locator(".block-textarea")).to_have_value("- Première puce\n  - Sous-puce")
    page.keyboard.press("Escape")

    assert "- Première puce\n  - Sous-puce\n- Deuxième puce" in wiki.fichier("accueil/listes.md")


def test_tab_and_shift_tab_inside_a_block_move_a_line_with_its_sub_items(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", "---\ntitle: Glossaire métier\n---\n- a\n- b\n  - b1\n    - b11\n  - b2\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(1).click()
    textarea = page.locator(".block-textarea")
    page.keyboard.press("ControlOrMeta+ArrowUp")
    page.keyboard.press("ArrowDown")  # ligne « b1 »
    page.keyboard.press("Shift+Tab")
    expect(textarea).to_have_value("- b\n- b1\n  - b11\n  - b2")
    # Comme dans Notion : après Maj+Tab, « b2 » est devenu un sous-élément de « b1 » et le suit.
    page.keyboard.press("Tab")
    expect(textarea).to_have_value("- b\n  - b1\n    - b11\n    - b2")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")  # ligne « b2 »
    page.keyboard.press("Tab")
    expect(textarea).to_have_value("- b\n  - b1\n    - b11\n      - b2")


def test_shift_tab_to_the_top_level_makes_a_separate_block(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", "---\ntitle: Glossaire métier\n---\n- a\n  - a1\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(0).click()
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("ControlOrMeta+Enter")

    expect(wiki.bloc(1)).to_have_text("a1")
    assert wiki.corps("accueil/glossaire-metier.md") == "- a\n- a1\n"


# --- Raccourcis de mise en forme ---


def test_bold_italic_and_link_shortcuts(wiki):
    page = ouvrir_nouveau_bloc(wiki)
    textarea = page.locator(".block-textarea")

    page.keyboard.type("mot")
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.press("ControlOrMeta+b")
    expect(textarea).to_have_value("**mot**")
    page.keyboard.press("ControlOrMeta+b")
    expect(textarea).to_have_value("mot")
    page.keyboard.press("ControlOrMeta+i")
    expect(textarea).to_have_value("*mot*")
    page.keyboard.press("ControlOrMeta+i")
    page.keyboard.press("ControlOrMeta+k")
    expect(textarea).to_have_value("[mot](url)")
    page.keyboard.type("https://example.com")
    expect(textarea).to_have_value("[mot](https://example.com)")
    page.keyboard.press("ControlOrMeta+Enter")

    expect(page.locator(".link-external", has_text="mot")).to_have_attribute("href", "https://example.com")


# --- Lien vers une page existante ---


def test_double_bracket_lists_pages_and_inserts_a_link(wiki):
    page = ouvrir_nouveau_bloc(wiki)

    page.keyboard.type("Voir [[archi")
    expect(page.locator(".link-picker .picker-title")).to_have_text(["Architecture"])
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("Voir [Architecture](architecture.md)")
    page.keyboard.press("ControlOrMeta+Enter")

    page.locator(".link-page", has_text="Architecture").click()
    expect(page.locator("h1")).to_have_text("Architecture")


def test_at_sign_lists_pages_without_accents_and_arrows_choose(wiki):
    page = ouvrir_nouveau_bloc(wiki)

    page.keyboard.type("Voir @mise")
    expect(page.locator(".link-picker .picker-title")).to_have_text(["Mise en forme"])
    page.keyboard.press("Escape")
    expect(page.locator(".link-picker")).to_be_hidden()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("@r")
    expect(page.locator(".link-picker .picker-title", has_text="Routes")).to_be_visible()
    titles = page.locator(".link-picker .picker-title").all_text_contents()
    assert "Routes" in titles
    for _ in range(titles.index("Routes")):
        page.keyboard.press("ArrowDown")
    page.keyboard.press("Tab")

    expect(page.locator(".block-textarea")).to_have_value("[Routes](architecture/api/routes.md)")


def test_the_page_list_does_not_need_the_whole_tree(wiki):
    """Sur un gros wiki, l'arborescence complète n'est plus chargée : les pages sont cherchées par titre."""
    wiki.page.route("**/tree", lambda route: route.abort())
    wiki.page.route("**/tree?*", lambda route: route.fulfill(json={"id": "accueil", "title": "Accueil", "has_children": False, "children": []}))
    page = ouvrir_nouveau_bloc(wiki)

    page.keyboard.type("Voir [[rout")

    expect(page.locator(".link-picker .picker-title")).to_have_text(["Routes"])


def test_an_email_address_does_not_open_the_page_list(wiki):
    page = ouvrir_nouveau_bloc(wiki)

    page.keyboard.type("contact@example")

    expect(page.locator(".link-picker")).to_be_hidden()


# --- Types de callout dans le menu « / » ---


def test_slash_menu_offers_every_callout_type(wiki):
    page = ouvrir_nouveau_bloc(wiki)

    page.keyboard.type("/callout")
    expect(page.locator(".slash-menu .slash-item")).to_have_count(13)
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("/avert")
    expect(page.locator(".slash-menu .slash-item")).to_have_text(["⚠Callout Avertissement"])
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("> [!warning]\n> ")
    page.keyboard.type("Attention.")
    page.keyboard.press("ControlOrMeta+Enter")

    # Titre par défaut : le type, comme dans Obsidian.
    expect(page.locator('.callout[data-callout="warning"] .callout-title')).to_have_text("Warning")
    expect(page.locator('.callout[data-callout="warning"] .callout-content')).to_have_text("Attention.")


# --- Pages qui pointent ici ---


def test_backlinks_are_listed_on_demand_at_the_bottom_of_the_page(wiki):
    """Les trouver parcourt tout le wiki : seulement quand on les demande."""
    asked = []
    wiki.page.on("request", lambda request: "/backlinks/" in request.url and asked.append(request.url))
    page = wiki.ouvrir("accueil/architecture/api", "API")
    expect(page.locator(".blocks [data-block]").first).to_be_visible()
    page.wait_for_timeout(300)
    assert asked == []

    page.get_by_role("button", name="Pages qui pointent ici").click()

    expect(page.locator(".backlinks a")).to_have_text(["Architecture", "Mise en forme"])
    page.locator(".backlinks a", has_text="Mise en forme").click()
    expect(page.locator("h1")).to_have_text("Mise en forme")


def test_no_page_links_here_is_said(wiki):
    page = wiki.ouvrir("accueil/callouts", "Callouts")

    page.get_by_role("button", name="Pages qui pointent ici").click()

    expect(page.locator(".backlinks")).to_contain_text("Aucune page ne pointe ici.")

"""Lecture : navigation, rendu, liens, recherche, table des matières."""

import re

import pytest
from playwright.sync_api import expect

PAGES = [
    ("accueil", "Accueil"),
    ("accueil/architecture", "Architecture"),
    ("accueil/architecture/api", "API"),
    ("accueil/blocs-simples", "Blocs simples"),
    ("accueil/callouts", "Callouts"),
    ("accueil/listes", "Listes"),
    ("accueil/mise-en-forme", "Mise en forme"),
    ("accueil/guide-utilisateur/manuel-complet", "Manuel complet"),
]


@pytest.mark.parametrize(("chemin", "titre"), PAGES)
def test_every_example_page_renders(wiki, chemin, titre):
    wiki.ouvrir(chemin, titre)

    expect(wiki.page.locator(".blocks [data-block]").first).to_be_visible()


def test_opening_the_site_lands_on_the_first_workspace_main_page(wiki):
    wiki.page.goto(wiki.base + "/")

    expect(wiki.page).to_have_url(re.compile(r"#/exemple1/accueil$"))


def test_the_sidebar_tree_shows_only_the_pages_that_have_sub_pages(wiki):
    page = wiki.ouvrir("accueil", "Accueil")

    expect(page.locator(".tree-link")).to_have_text(["Accueil", "Architecture", "Guide utilisateur"])


def test_the_sidebar_tree_opens_the_path_to_the_current_page(wiki):
    page = wiki.ouvrir("accueil/architecture/api/routes", "Routes")

    # Routes n'a pas de sous-pages : elle n'est pas dans l'arbre, la page de l'arbre qui la contient est marquée.
    expect(page.locator(".tree-link")).to_have_text(["Accueil", "Architecture", "API", "Guide utilisateur"])
    expect(page.locator(".tree-row.current")).to_have_text("API")


def test_going_to_another_page_does_not_wait_for_the_whole_tree(wiki):
    """Sur un gros wiki, l'arborescence est la plus lourde des réponses : la page s'affiche sans l'attendre."""
    page = wiki.ouvrir("accueil", "Accueil")
    expect(page.locator(".tree-link", has_text="Architecture")).to_be_visible()
    page.route("**/branch/**", lambda route: None)  # l'arborescence ne répond plus

    page.locator(".tree-link", has_text="Architecture").click()

    expect(page.locator("h1")).to_have_text("Architecture")
    expect(page.locator(".tree-row.current")).to_contain_text("Architecture")


def test_download_the_page_as_markdown(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    with page.expect_download() as download:
        page.click("#download-link")

    assert download.value.suggested_filename == "glossaire-metier.md"
    with open(download.value.path(), encoding="utf-8") as file:
        assert file.read() == wiki.fichier("accueil/glossaire-metier.md")


def test_unfolding_a_page_asks_only_for_its_branch(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    expect(page.locator(".tree-link", has_text="API")).to_have_count(0)  # branche repliée : pas chargée
    # Les sous-pages du guide n'ont pas de sous-pages : rien à déplier.
    expect(page.get_by_role("button", name="Déplier Guide utilisateur")).to_have_count(0)

    with page.expect_request("**/branch/accueil/architecture"):
        page.get_by_role("button", name="Déplier Architecture").click()

    expect(page.locator(".tree-link", has_text="API")).to_be_visible()


def test_unfolded_branches_are_not_kept_from_one_visit_to_the_next(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    page.get_by_role("button", name="Déplier Architecture").click()
    expect(page.locator(".tree-link", has_text="API")).to_be_visible()

    page.reload()

    expect(page.locator("h1")).to_have_text("Accueil")
    expect(page.locator(".tree-link", has_text="Architecture")).to_be_visible()
    expect(page.locator(".tree-link", has_text="API")).to_have_count(0)


def test_workspace_switcher(wiki):
    page = wiki.ouvrir("accueil", "Accueil")

    page.click("#workspace-button")
    page.click(".workspace-menu a:has-text('exemple2')")

    expect(page.locator("h1")).to_have_text("Notes personnelles")
    expect(page.locator("#workspace-name")).to_have_text("exemple2")


def test_a_breadcrumb_item_leads_straight_to_its_page(wiki):
    page = wiki.ouvrir("accueil/architecture/api", "API")

    page.locator(".breadcrumb .crumb", has_text="Architecture").click()

    expect(page.locator("h1")).to_have_text("Architecture")
    expect(page.locator(".crumb-menu")).to_have_count(0)
    page.locator(".breadcrumb .crumb", has_text="Accueil").click()
    expect(page.locator("h1")).to_have_text("Accueil")


def test_page_links_lead_to_pages_and_broken_links_are_marked(wiki):
    page = wiki.ouvrir("accueil/mise-en-forme", "Mise en forme")

    expect(page.locator(".link-broken")).to_have_text(["ne mène nulle part"])
    page.locator(".link-page", has_text="Glossaire métier").click()
    expect(page.locator("h1")).to_have_text("Glossaire métier")


def test_link_addresses_written_apart_are_kept_but_not_shown(wiki):
    wiki.ecrire("accueil/refs.md", "---\ntitle: Références\n---\nVoir [la doc][1].\n\n[1]: https://example.com\n")
    page = wiki.ouvrir("accueil/refs", "Références")

    expect(page.locator(".blocks a", has_text="la doc")).to_have_attribute("href", "https://example.com")
    expect(page.locator(".blocks")).not_to_contain_text("[1]:")


def test_search_with_keyboard_shortcut(wiki):
    page = wiki.ouvrir("accueil", "Accueil")

    page.keyboard.press("Control+k")
    expect(page.locator("#search")).to_be_focused()
    page.keyboard.type("metier glossaire")

    expect(page.locator(".search-result .search-title").first).to_have_text("Glossaire métier")
    expect(page.locator(".search-results mark").first).to_have_text("Glossaire")
    expect(page.locator("#tree")).to_be_hidden()
    page.keyboard.press("Enter")
    expect(page.locator("h1")).to_have_text("Glossaire métier")
    expect(page.locator("#search")).to_have_value("")


def test_search_without_result_and_escape(wiki):
    page = wiki.ouvrir("accueil", "Accueil")

    page.fill("#search", "zzzzz")
    expect(page.locator(".search-empty")).to_have_text("Aucun résultat.")
    page.locator("#search").press("Escape")
    expect(page.locator("#search")).to_have_value("")
    expect(page.locator("#tree")).to_be_visible()


def test_clearing_the_search_before_the_answer_arrives_keeps_the_tree(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    waiting = []
    page.route("**/search?**", lambda route: waiting.append(route))  # réponse retenue jusqu'à ce que le champ soit vidé

    page.fill("#search", "glossaire")
    while not waiting:
        page.wait_for_timeout(20)
    page.fill("#search", "")
    page.wait_for_timeout(300)
    waiting[0].continue_()
    page.wait_for_timeout(300)

    expect(page.locator("#tree")).to_be_visible()
    expect(page.locator("#search-results")).to_be_hidden()


def test_a_late_failure_of_an_older_search_keeps_the_newer_results(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    held = []

    def hold_the_first(route):
        if held or "q=glo&" not in route.request.url + "&":
            route.continue_()
        else:
            held.append(route)  # première recherche, retenue puis en échec

    page.route("**/search?**", hold_the_first)
    page.fill("#search", "glo")
    while not held:
        page.wait_for_timeout(20)
    page.fill("#search", "glossaire")
    expect(page.locator(".search-result .search-title").first).to_have_text("Glossaire métier")
    held[0].abort()
    page.wait_for_timeout(300)

    expect(page.locator("#search-results")).to_be_visible()


def test_search_highlights_the_right_word_after_an_emoji(wiki):
    wiki.ecrire("accueil/zephyr.md", "---\ntitle: 📄 Le zéphyr\n---\n")
    page = wiki.ouvrir("accueil", "Accueil")

    page.fill("#search", "zephyr")

    expect(page.locator(".search-results mark")).to_have_text(["zéphyr"])


def test_table_of_contents_is_closed_by_default_and_lists_every_heading(wiki):
    page = wiki.ouvrir("accueil/guide-utilisateur/manuel-complet", "Manuel complet")
    expect(page.locator("#outline")).to_be_hidden()

    page.click("#outline-button")

    entries = page.locator("#outline-list a")
    expect(entries).to_have_count(page.locator(".block-heading").count())
    entries.filter(has_text="Savoir où l'on est").click()
    expect(page.locator("#outline-list a.active")).to_have_text("Savoir où l'on est")


def test_table_of_contents_choice_is_remembered(wiki):
    page = wiki.ouvrir("accueil/guide-utilisateur/manuel-complet", "Manuel complet")
    page.click("#outline-button")

    page.reload()

    expect(page.locator("#outline")).to_be_visible()


def test_table_of_contents_absent_on_a_page_without_headings(wiki):
    page = wiki.ouvrir("accueil", "Accueil")

    expect(page.locator("#outline-button")).to_be_hidden()


def test_table_of_contents_on_a_narrow_screen_closes_after_a_choice(wiki):
    wiki.page.set_viewport_size({"width": 900, "height": 700})
    page = wiki.ouvrir("accueil/guide-utilisateur/manuel-complet", "Manuel complet")

    page.click("#outline-button")
    expect(page.locator("#outline")).to_be_visible()
    page.locator("#outline-list a").nth(3).click()

    expect(page.locator("#outline")).to_be_hidden()


def test_headings_have_a_blue_background_across_the_whole_page_width(wiki):
    page = wiki.ouvrir("accueil/guide-utilisateur/manuel-complet", "Manuel complet")
    paragraph_width = page.locator(".block-paragraph").first.bounding_box()["width"]

    fonds = []
    for level in range(1, 6):
        heading = page.locator(f".block-heading.level-{level}").first
        fond = heading.evaluate("h => getComputedStyle(h).backgroundColor")
        red, green, blue, alpha = (float(x) for x in fond.removeprefix("rgba(").removesuffix(")").split(","))
        assert blue > red and blue > green and alpha > 0, f"niveau {level} : {fond}"
        assert heading.bounding_box()["width"] >= paragraph_width
        fonds.append(alpha)

    # Plus le titre est important, plus son fond est soutenu.
    assert fonds == sorted(fonds, reverse=True)


def test_child_pages_are_blocks_among_the_others(wiki):
    wiki.ecrire(
        "accueil/architecture.md",
        "---\ntitle: Architecture\n---\nAvant.\n\n[API](architecture/api.md)\n\n> [!note]\n> Entre deux.\n\n"
        "[Persistance](architecture/persistance.md)\n\nAprès.\n",
    )
    page = wiki.ouvrir("accueil/architecture", "Architecture")

    expect(page.locator(".blocks > [data-block]")).to_have_count(5)
    expect(page.locator(".blocks a.link-page")).to_have_text(["API", "Persistance"])
    expect(page.locator(".children h2")).to_have_count(0)
    expect(page.locator(".children a.link-page")).to_have_count(0)


def test_a_child_page_without_link_shows_as_a_page_block_at_the_end(wiki):
    wiki.ecrire("accueil/architecture.md", "---\ntitle: Architecture\n---\nVoir [API](architecture/api.md).\n")
    page = wiki.ouvrir("accueil/architecture", "Architecture")

    expect(page.locator(".blocks a.link-page")).to_have_text(["API"])
    expect(page.locator(".children a.link-page")).to_have_text(["Persistance"])
    page.click(".children a.link-page")
    expect(page.locator("h1")).to_have_text("Persistance")


def test_on_a_phone_the_workspace_switcher_is_visible_in_the_open_panel(wiki):
    page = wiki.page
    page.set_viewport_size({"width": 390, "height": 664})
    wiki.ouvrir("accueil", "Accueil")

    page.click(".menu-button")

    expect(page.locator("#workspace-button")).to_be_in_viewport(ratio=1)


def test_the_sidebar_folds_away_and_stays_folded(wiki):
    page = wiki.page
    page.set_viewport_size({"width": 1200, "height": 700})
    wiki.ouvrir("accueil", "Accueil")
    show = page.get_by_role("button", name="Afficher la navigation")
    expect(show).to_be_hidden()

    page.get_by_role("button", name="Replier le menu").click()

    expect(page.locator("#sidebar")).to_be_hidden()
    expect(show).to_be_visible()
    wiki.ouvrir("accueil/listes", "Listes")
    expect(page.locator("#sidebar")).to_be_hidden()  # retenu d'une page à l'autre
    page.reload()
    expect(page.locator("#sidebar")).to_be_hidden()  # et d'une visite à l'autre

    show.click()

    expect(page.locator("#sidebar")).to_be_visible()
    expect(show).to_be_hidden()

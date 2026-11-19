"""Écriture : Markdown complet, titre, workspace, page enfant, corbeille."""

from playwright.sync_api import expect


def test_edit_the_whole_markdown(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click("#edit-button")
    textarea = page.locator(".source-textarea")
    expect(textarea).to_have_value(wiki.corps("accueil/glossaire-metier.md"))
    textarea.press("End")
    textarea.press("Control+End")
    page.keyboard.type("\n**Bloc** : unité de découpage d'une page.")
    textarea.press("Control+s")

    expect(page.locator(".block-paragraph").last).to_have_text("Bloc : unité de découpage d'une page.")
    assert wiki.fichier("accueil/glossaire-metier.md").startswith("---\ntitle: Glossaire métier\n---\n")


def test_saving_after_an_outside_change_is_refused_without_overwriting(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click("#edit-button")
    expect(page.locator(".source-textarea")).to_be_visible()
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\nAjout extérieur.\n")

    page.fill(".source-textarea", "Écrasement.")
    page.click(".button.primary")

    expect(page.locator(".editor-status.error")).to_contain_text("modifiée entre-temps")
    assert "Ajout extérieur." in wiki.fichier("accueil/glossaire-metier.md")
    page.click(".editor-status .button")
    expect(page.locator(".source-textarea")).to_have_value(wiki.corps("accueil/glossaire-metier.md"))
    page.keyboard.press("Escape")
    expect(page.locator(".blocks")).to_be_visible()


def test_rename_a_page_in_place(wiki):
    page = wiki.ouvrir("accueil/listes", "Listes")

    title = page.locator("h1.page-title")
    title.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("Listes et puces")
    page.keyboard.press("Enter")

    expect(page.locator(".tree-row.current")).to_have_text("Listes et puces")
    expect(page.locator(".breadcrumb .current")).to_have_text("Listes et puces")
    assert wiki.fichier("accueil/listes.md").startswith("---\ntitle: Listes et puces\n---\n")


def test_rename_escape_cancels_and_empty_title_is_refused(wiki):
    page = wiki.ouvrir("accueil/listes", "Listes")
    title = page.locator("h1.page-title")

    title.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("Ne pas garder")
    page.keyboard.press("Escape")
    expect(title).to_have_text("Listes")

    title.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.press("Backspace")
    page.keyboard.press("Enter")
    expect(page.locator(".toast.error")).to_contain_text("vide")
    expect(title).to_have_text("Listes")


def test_create_a_workspace_and_refuse_a_duplicate(wiki):
    page = wiki.ouvrir("accueil", "Accueil")

    page.click("#workspace-button")
    page.click(".menu-action")
    page.fill(".menu-input", "Projet Été 2026")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Projet Été 2026")
    expect(page.locator("#workspace-name")).to_have_text("projet-ete-2026")
    assert wiki.fichier("projet-ete-2026.md", workspace="projet-ete-2026") == "---\ntitle: Projet Été 2026\n---\n"

    page.click("#workspace-button")
    page.click(".menu-action")
    page.fill(".menu-input", "projet ete 2026 !")
    page.keyboard.press("Enter")
    expect(page.locator(".menu-error")).to_contain_text("existe déjà")


def test_create_a_child_page_from_the_block_menu(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(0).hover()
    page.click(".block-handle .drag")
    page.click(".block-menu-item:has-text('Nouvelle page en dessous')")
    page.fill(".page-create-input", "Termes techniques")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Termes techniques")
    expect(page.locator(".breadcrumb .crumb")).to_have_text(["Accueil", "Glossaire métier", "Termes techniques"])
    assert wiki.corps("accueil/glossaire-metier.md").split("\n\n")[1] == "[Termes techniques](glossaire-metier/termes-techniques.md)"


def test_create_a_child_page_with_the_page_command(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".blocks-end")
    page.keyboard.type("/page Sous-page")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Sous-page")
    assert wiki.corps("accueil/glossaire-metier.md").endswith("[Sous-page](glossaire-metier/sous-page.md)\n")


def test_create_a_child_page_with_a_taken_name_is_refused(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    before = wiki.fichier("accueil.md")

    page.click(".blocks-end")
    page.keyboard.type("/page ARCHITECTURE !")
    page.keyboard.press("Enter")

    expect(page.locator(".toast.error")).to_contain_text("existe déjà")
    assert wiki.fichier("accueil.md") == before


def test_delete_and_restore_a_page(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    expect(page.locator("#delete-button")).to_be_hidden()  # page principale

    wiki.ouvrir("accueil/architecture", "Architecture")
    page.click("#delete-button")
    expect(page.locator("h1")).to_have_text("Accueil")
    expect(page.locator(".tree-link", has_text="Architecture")).to_have_count(0)

    wiki.ouvrir("accueil/mise-en-forme", "Mise en forme")
    expect(page.locator(".link-broken", has_text="API")).to_be_visible()

    page.click("#trash-link")
    expect(page.locator(".trash-title")).to_have_text(["Architecture"])
    expect(page.locator(".trash-meta")).to_contain_text("avec 3 pages enfants")
    page.click(".trash-item .trash-restore")
    expect(page.locator("h1")).to_have_text("Architecture")

    wiki.ouvrir("accueil/mise-en-forme", "Mise en forme")
    expect(page.locator(".link-page", has_text="API")).to_be_visible()


def test_a_page_whose_parent_is_in_the_trash_is_restored_under_the_main_page(wiki):
    page = wiki.ouvrir("accueil/architecture/api", "API")
    page.click("#delete-button")
    expect(page.locator("h1")).to_have_text("Architecture")
    page.click("#delete-button")
    expect(page.locator("h1")).to_have_text("Accueil")

    page.click("#trash-link")
    page.locator(".trash-item", has_text="API").locator(".trash-restore").click()

    expect(page.locator("h1")).to_have_text("API")
    expect(page.locator(".toast").last).to_contain_text("sous la page principale")
    assert (wiki.racine / "exemple1/wiki/accueil/api.md").exists()

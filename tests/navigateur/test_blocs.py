"""Édition par blocs : saisie, listes, poignée, glisser-déposer, menu « / »."""

from playwright.sync_api import expect

SIMPLE = "---\ntitle: Glossaire métier\n---\nUn.\n\nDeux.\n\n- trois\n- quatre\n\nCinq.\n"


def test_edit_a_block_then_enter_opens_a_new_block(wiki):
    page = wiki.ouvrir("accueil/listes", "Listes")

    wiki.bloc(0).click()
    textarea = page.locator(".block-textarea")
    expect(textarea).to_have_value(wiki.corps("accueil/listes.md").split("\n\n")[0])
    textarea.press("End")
    page.keyboard.type(" Modifié.")
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.type("Nouveau **paragraphe**.")
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.press("Escape")

    expect(page.locator(".block-textarea")).to_have_count(0)
    assert "éléments numérotés. Modifié.\n\nNouveau **paragraphe**.\n\n## Puces" in wiki.fichier("accueil/listes.md")


def test_enter_continues_a_list_and_exits_it_on_an_empty_item(wiki):
    page = wiki.ouvrir("accueil/listes", "Listes")

    page.locator(".block-list > [data-block]").first.click()
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("- ")
    page.keyboard.type("Puce ajoutée")
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("- ")
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.press("Escape")

    expect(page.locator(".block-textarea")).to_have_count(0)
    assert "- Première puce\n- Puce ajoutée\n- Deuxième puce" in wiki.fichier("accueil/listes.md")


def test_block_menu_moves_and_deletes(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", SIMPLE)
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(0).hover()
    page.click(".block-handle .drag")
    expect(page.locator(".block-menu-item:has-text('Monter')")).to_be_disabled()
    page.click(".block-menu-item:has-text('Descendre')")
    expect(wiki.bloc(0)).to_have_text("Deux.")

    wiki.bloc(1).hover()
    page.click(".block-handle .drag")
    page.click(".block-menu-item:has-text('Supprimer')")
    expect(wiki.bloc(1)).to_have_text("trois")
    assert wiki.corps("accueil/glossaire-metier.md") == "Deux.\n\n- trois\n- quatre\n\nCinq.\n"


def test_drag_and_drop_a_block_with_the_handle(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", SIMPLE)
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(0).hover()
    page.locator(".block-handle .drag").drag_to(wiki.bloc(4), target_position={"x": 20, "y": 3})

    expect(wiki.bloc(3)).to_have_text("Un.")
    assert wiki.corps("accueil/glossaire-metier.md") == "Deux.\n\n- trois\n- quatre\n\nUn.\n\nCinq.\n"


def test_drag_a_list_item_to_the_top(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", SIMPLE)
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(3).hover()
    page.locator(".block-handle .drag").drag_to(wiki.bloc(0), target_position={"x": 20, "y": 3})

    expect(wiki.bloc(0)).to_have_text("quatre")
    assert wiki.corps("accueil/glossaire-metier.md") == "- quatre\n\nUn.\n\nDeux.\n\n- trois\n\nCinq.\n"


def test_handle_stays_visible_while_moving_to_it(wiki):
    page = wiki.ouvrir("accueil/listes", "Listes")
    for block in (wiki.bloc(0), page.locator(".block-list > [data-block]").first):
        box = block.bounding_box()
        y = box["y"] + 8
        page.mouse.move(box["x"] + 40, y)
        target = page.locator(".block-handle .drag").bounding_box()
        x = box["x"] + 40
        while x > target["x"] + 5:
            x -= 4
            page.mouse.move(x, y)
            expect(page.locator(".block-handle")).to_be_visible()
        page.mouse.click(target["x"] + 5, y)
        expect(page.locator(".block-menu")).to_be_visible()
        page.mouse.click(1150, 880)


def test_checkbox_is_toggled_by_a_click(wiki):
    page = wiki.ouvrir("accueil/blocs-simples", "Blocs simples")

    page.locator(".block-todo:not(.checked) input").first.click()

    expect(page.locator(".block-todo.checked")).to_have_count(3)
    assert "- [x] Ajouter l'édition par blocs" in wiki.fichier("accueil/blocs-simples.md")


def test_write_on_an_empty_page(wiki):
    wiki.ecrire("accueil/vide.md", "---\ntitle: Vide\n---\n")
    page = wiki.ouvrir("accueil/vide", "Vide")

    expect(page.locator(".blocks-end")).to_contain_text("Cliquez ici pour écrire")
    page.click(".blocks-end")
    page.keyboard.type("# Mon titre")
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.type("Premier texte.")
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.press("Escape")

    expect(page.locator(".block-heading")).to_have_text("Mon titre")
    assert wiki.fichier("accueil/vide.md") == "---\ntitle: Vide\n---\n# Mon titre\n\nPremier texte.\n"


def test_plus_button_opens_the_slash_menu(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(0).hover()
    page.click(".block-handle .handle-button >> nth=0")

    expect(page.locator(".slash-menu .slash-item")).to_have_count(30)
    page.keyboard.type("callout note")
    expect(page.locator(".slash-menu .slash-item")).to_have_text(["✎Callout Note"])
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("> [!note]\n> ")
    page.keyboard.type("Un callout créé par le menu.")
    page.keyboard.press("Control+Enter")

    expect(page.locator(".block-callout")).to_contain_text("Un callout créé par le menu.")
    assert "> [!note]\n> Un callout créé par le menu." in wiki.fichier("accueil/glossaire-metier.md")


def test_callout_on_several_lines(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".blocks-end")
    page.keyboard.type("/callout note")
    page.keyboard.press("Enter")
    page.keyboard.type("Première ligne")
    page.keyboard.press("Shift+Enter")
    expect(page.locator(".block-textarea")).to_have_value("> [!note]\n> Première ligne\n> ")
    page.keyboard.type("Deuxième ligne")
    page.keyboard.press("Control+Enter")

    expect(page.locator(".callout-content")).to_have_text("Première ligne\nDeuxième ligne")
    assert "> [!note]\n> Première ligne\n> Deuxième ligne" in wiki.fichier("accueil/glossaire-metier.md")


def test_slash_menu_with_arrows_accents_and_escape(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".blocks-end")
    page.keyboard.type("/titre")
    expect(page.locator(".slash-menu .slash-item")).to_have_text(["H1Titre 1", "H2Titre 2", "H3Titre 3"])
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    page.keyboard.type("Section ajoutée")
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("")

    page.keyboard.type("/numerot")
    expect(page.locator(".slash-menu .slash-item")).to_have_text(["1.Liste numérotée"])
    page.keyboard.press("Escape")
    expect(page.locator(".slash-menu")).to_be_hidden()
    expect(page.locator(".block-textarea")).to_have_value("/numerot")
    page.keyboard.press("Escape")

    assert "## Section ajoutée" in wiki.fichier("accueil/glossaire-metier.md")


def test_slash_separator_is_inserted_at_once(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".blocks-end")
    page.keyboard.type("/sep")
    page.keyboard.press("Enter")

    expect(page.locator(".block-divider")).to_have_count(1)
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.press("Escape")


def test_plus_then_page_creates_a_child_page_there(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(0).hover()
    page.click(".block-handle .handle-button >> nth=0")
    page.keyboard.type("page")
    page.keyboard.press("Enter")
    page.fill(".page-create-input", "Page via le plus")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Page via le plus")
    assert wiki.corps("accueil/glossaire-metier.md").split("\n\n")[1] == "[Page via le plus](glossaire-metier/page-via-le-plus.md)"


def test_abandoned_plus_adds_nothing(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    before = wiki.fichier("accueil/glossaire-metier.md")

    wiki.bloc(0).hover()
    page.click(".block-handle .handle-button >> nth=0")
    expect(page.locator(".slash-menu")).to_be_visible()
    page.mouse.click(700, 800)

    expect(page.locator(".block-textarea")).to_have_count(0)
    assert wiki.fichier("accueil/glossaire-metier.md") == before


def test_enter_on_an_empty_block_makes_an_empty_line(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", "---\ntitle: Glossaire métier\n---\nAvant.\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(0).click()
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.press("Enter")  # bloc vide : une ligne vide
    expect(wiki.bloc(1)).to_be_attached()
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.type("Après.")
    page.keyboard.press("Enter")
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.press("Escape")

    expect(page.locator(".blocks [data-block]")).to_have_count(3)
    assert wiki.corps("accueil/glossaire-metier.md") == "Avant.\n\n&nbsp;\n\nAprès.\n"


def test_an_empty_line_opens_empty_and_backspace_removes_it(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", "---\ntitle: Glossaire métier\n---\nAvant.\n\n&nbsp;\n\nAprès.\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    assert wiki.bloc(1).bounding_box()["height"] > 10  # la ligne vide occupe une ligne

    wiki.bloc(1).click()
    expect(page.locator(".block-textarea")).to_have_value("")
    page.keyboard.press("Backspace")

    # Pendant la saisie, la ligne est remplacée par la zone de texte : on attend la page redessinée.
    expect(page.locator(".block-textarea")).to_have_count(0)
    expect(page.locator(".blocks [data-block]")).to_have_count(2)
    assert wiki.corps("accueil/glossaire-metier.md") == "Avant.\n\nAprès.\n"


def test_leaving_an_empty_line_unchanged_keeps_it(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", "---\ntitle: Glossaire métier\n---\nAvant.\n\n&nbsp;\n\nAprès.\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(1).click()
    page.keyboard.press("Escape")
    wiki.bloc(1).click()
    page.mouse.click(1150, 880)

    expect(page.locator(".blocks [data-block]")).to_have_count(3)
    assert wiki.corps("accueil/glossaire-metier.md") == "Avant.\n\n&nbsp;\n\nAprès.\n"


def test_callouts_look_like_obsidian(wiki):
    wiki.ecrire(
        "accueil/glossaire-metier.md",
        "---\ntitle: Glossaire métier\n---\n> [!error]\n> Rouge.\n\n> [!tip]- Replié\n> Caché.\n\n"
        "> [!example] Riche\n> - une puce\n>\n> > [!danger] Imbriqué\n> > Dedans.\n",
    )
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.emulate_media(color_scheme="light")

    erreur = page.locator('.blocks > [data-callout="danger"]')
    expect(erreur.locator(".callout-title")).to_have_text("Error")
    expect(erreur.locator(".callout-icon svg path")).to_have_count(1)  # éclair (lucide-zap)
    assert erreur.evaluate("e => getComputedStyle(e).backgroundColor") == "rgba(233, 49, 71, 0.1)"
    assert erreur.locator(".callout-title").evaluate("e => getComputedStyle(e).color") == "rgb(233, 49, 71)"

    replie = page.locator('[data-callout="tip"]')
    expect(replie.locator(".callout-content")).to_be_hidden()
    replie.locator(".callout-title").click()
    expect(replie.locator(".callout-content")).to_have_text("Caché.")
    expect(page.locator(".block-textarea")).to_have_count(0)  # replier n'ouvre pas la modification

    riche = page.locator('[data-callout="example"]')
    expect(riche.locator(".callout-content li")).to_have_text(["une puce"])
    expect(riche.locator('.callout-content [data-callout="danger"] .callout-content')).to_have_text("Dedans.")


def test_callout_colors_follow_obsidian_dark_theme(wiki):
    wiki.ecrire("accueil/glossaire-metier.md", "---\ntitle: Glossaire métier\n---\n> [!danger]\n> Rouge.\n")
    page = wiki.page
    page.emulate_media(color_scheme="dark")
    wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    callout = page.locator('[data-callout="danger"]')
    assert callout.evaluate("e => getComputedStyle(e).backgroundColor") == "rgba(251, 70, 76, 0.1)"

"""Pièces jointes : un bloc avec le fichier, qui s'ouvre au clic."""

from playwright.sync_api import expect

PAGE = "accueil/glossaire-metier.md"


def joindre(page, nom: str, contenu: bytes, mime: str = "application/pdf", saisie: str = "/pièce") -> None:
    expect(page.locator(".block-textarea")).to_be_focused()
    # L'interception du sélecteur de fichiers est mise en place avant de taper : sinon elle peut arriver trop tard.
    with page.expect_file_chooser() as choix:
        page.keyboard.type(saisie)
        expect(page.locator(".slash-menu .slash-item")).to_have_count(1)
        page.keyboard.press("Enter")
    choix.value.set_files({"name": nom, "mimeType": mime, "buffer": contenu})


def test_attach_a_file_at_the_end_and_open_it(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".blocks-end")
    joindre(page, "rapport annuel.pdf", b"%PDF-1.7 contenu")

    lien = page.locator(".block-attachment a.link-file")
    expect(lien).to_have_text("rapport annuel.pdf")
    assert wiki.corps(PAGE).rstrip().endswith("[rapport annuel.pdf](glossaire-metier/rapport%20annuel.pdf)")
    assert (wiki.racine / "exemple1/wiki/accueil/glossaire-metier/rapport annuel.pdf").read_bytes() == b"%PDF-1.7 contenu"

    # Le lien ouvre le fichier dans un nouvel onglet, avec la session de la personne connectée.
    expect(lien).to_have_attribute("target", "_blank")
    href = lien.get_attribute("href")
    assert href == "/api/workspaces/exemple1/files/accueil/glossaire-metier/rapport%20annuel.pdf"
    assert page.request.get(wiki.base + href).body() == b"%PDF-1.7 contenu"


def test_attach_from_the_plus_button_between_two_blocks(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    wiki.bloc(0).hover()
    page.click(".block-handle .handle-button >> nth=0")
    joindre(page, "tableau.xlsx", b"PK", "application/vnd.ms-excel", saisie="pièce")  # le « + » a déjà tapé « / »

    expect(page.locator(".blocks > [data-block='1'] a.link-file")).to_have_text("tableau.xlsx")
    assert wiki.corps(PAGE).split("\n\n")[1] == "[tableau.xlsx](glossaire-metier/tableau.xlsx)"


def test_an_attachment_block_is_a_band_across_the_page(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".blocks-end")
    joindre(page, "rapport.pdf", b"%PDF-1.7")

    bande = page.locator(".block-attachment a.link-file").bounding_box()
    blocs = page.locator(".blocks").bounding_box()
    assert bande["width"] > blocs["width"] * 0.9


def test_cancelling_the_file_choice_changes_nothing(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    before = wiki.fichier(PAGE)

    page.click(".blocks-end")
    expect(page.locator(".block-textarea")).to_be_focused()
    with page.expect_file_chooser() as choix:
        page.keyboard.type("/pièce")
        expect(page.locator(".slash-menu .slash-item")).to_have_count(1)
        page.keyboard.press("Enter")
    choix.value.set_files([])

    page.wait_for_timeout(300)
    assert wiki.fichier(PAGE) == before

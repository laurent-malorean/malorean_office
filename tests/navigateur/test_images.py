"""Images : jointes par le menu, glissées depuis l'ordinateur ou collées ; affichées dans la page, en grand au clic."""

import base64

from playwright.sync_api import expect

from tests.navigateur.test_pieces_jointes import joindre

PAGE = "accueil/glossaire-metier.md"
# Une vraie image PNG d'un pixel : le navigateur doit pouvoir l'afficher.
PIXEL = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
PIXEL_B64 = base64.b64encode(PIXEL).decode()


def fichiers(page, *noms: str):
    """Un DataTransfer du navigateur qui porte ces fichiers (des images PNG d'un pixel, ou un PDF)."""
    return page.evaluate_handle(
        """([noms, png]) => {
            const data = new DataTransfer();
            const octets = Uint8Array.from(atob(png), (c) => c.charCodeAt(0));
            for (const nom of noms) {
                const pdf = nom.endsWith(".pdf");
                data.items.add(new File([pdf ? "%PDF-1.7" : octets], nom, { type: pdf ? "application/pdf" : "image/png" }));
            }
            return data;
        }""",
        [list(noms), PIXEL_B64],
    )


def deposer(page, cible, data, en_haut: bool = True) -> None:
    box = cible.bounding_box()
    point = {"clientX": box["x"] + box["width"] / 2, "clientY": box["y"] + (2 if en_haut else box["height"] - 2)}
    cible.dispatch_event("dragenter", {"dataTransfer": data, **point})
    cible.dispatch_event("dragover", {"dataTransfer": data, **point})
    cible.dispatch_event("drop", {"dataTransfer": data, **point})


def coller(cible, data) -> None:
    """Un vrai événement « coller » (celui de Playwright ne porte pas le presse-papiers)."""
    cible.evaluate(
        "(node, data) => node.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }))",
        data,
    )


def test_an_attached_image_is_shown_in_the_page_and_saved_as_an_image(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".blocks-end")
    joindre(page, "photo.png", PIXEL, "image/png")

    image = page.locator(".block-image img")
    expect(image).to_have_attribute("src", "/api/workspaces/exemple1/files/accueil/glossaire-metier/photo.png")
    expect(image).to_have_attribute("alt", "photo.png")
    page.wait_for_function("document.querySelector('.block-image img').naturalWidth === 1")
    assert wiki.corps(PAGE).rstrip().endswith("![photo.png](glossaire-metier/photo.png)")


def test_clicking_an_image_shows_it_large_until_escape(wiki):
    (wiki.racine / "exemple1/wiki/accueil/glossaire-metier").mkdir()
    (wiki.racine / "exemple1/wiki/accueil/glossaire-metier/photo.png").write_bytes(PIXEL)
    wiki.ecrire(PAGE, "---\ntitle: Glossaire métier\n---\n![photo.png](glossaire-metier/photo.png)\n")
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    page.click(".block-image img")

    expect(page.locator(".image-viewer img")).to_be_visible()
    expect(page.locator(".block-textarea")).to_have_count(0)  # le clic n'ouvre pas la saisie du bloc
    page.keyboard.press("Escape")
    expect(page.locator(".image-viewer")).to_have_count(0)


def test_an_older_link_to_an_image_is_shown_as_an_image(wiki):
    (wiki.racine / "exemple1/wiki/accueil/glossaire-metier").mkdir()
    (wiki.racine / "exemple1/wiki/accueil/glossaire-metier/photo.png").write_bytes(PIXEL)
    wiki.ecrire(PAGE, "---\ntitle: Glossaire métier\n---\n[photo.png](glossaire-metier/photo.png)\n")

    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    expect(page.locator(".block-image img")).to_have_attribute("alt", "photo.png")


def test_files_dropped_between_two_blocks_are_attached_there(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    deposer(page, wiki.bloc(1), fichiers(page, "a.png", "notes.pdf"))

    expect(page.locator(".block-image img")).to_have_count(1)
    expect(page.locator(".block-attachment a.link-file")).to_have_text("notes.pdf")
    blocs = wiki.corps(PAGE).strip().split("\n\n")
    assert blocs[1:3] == ["![a.png](glossaire-metier/a.png)", "[notes.pdf](glossaire-metier/notes.pdf)"]
    assert blocs[3].startswith("**Page enfant**")


def test_the_drop_line_shows_where_files_will_go(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    data = fichiers(page, "a.png")
    box = wiki.bloc(1).bounding_box()

    wiki.bloc(1).dispatch_event("dragover", {"dataTransfer": data, "clientX": box["x"] + 5, "clientY": box["y"] + 2})

    expect(page.locator(".drop-line")).to_be_visible()


def test_files_dropped_elsewhere_on_the_page_go_to_the_end(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    deposer(page, page.locator("h1"), fichiers(page, "fin.png"))

    expect(page.locator(".block-image img")).to_have_count(1)
    assert wiki.corps(PAGE).rstrip().endswith("![fin.png](glossaire-metier/fin.png)")


def test_an_image_pasted_while_writing_a_block_goes_after_it(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    wiki.bloc(0).click()
    expect(page.locator(".block-textarea")).to_be_focused()

    coller(page.locator(".block-textarea"), fichiers(page, "capture.png"))

    expect(page.locator(".block-image img")).to_have_count(1)
    assert wiki.corps(PAGE).strip().split("\n\n")[1] == "![capture.png](glossaire-metier/capture.png)"


def test_an_image_pasted_in_an_empty_new_block_takes_its_place(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".blocks-end")
    expect(page.locator(".block-textarea")).to_be_focused()

    coller(page.locator(".block-textarea"), fichiers(page, "capture.png"))

    expect(page.locator(".block-image img")).to_have_count(1)
    assert wiki.corps(PAGE).strip().split("\n\n")[-1] == "![capture.png](glossaire-metier/capture.png)"
    assert len(wiki.corps(PAGE).strip().split("\n\n")) == 3


def test_an_image_pasted_on_the_page_goes_to_the_end(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    coller(page.locator("body"), fichiers(page, "capture.png"))

    expect(page.locator(".block-image img")).to_have_count(1)
    assert wiki.corps(PAGE).rstrip().endswith("![capture.png](glossaire-metier/capture.png)")


def test_a_pasted_web_address_becomes_a_clickable_link(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".blocks-end")
    page.keyboard.type("Voir ")

    page.locator(".block-textarea").evaluate(
        """(node) => {
            const data = new DataTransfer();
            data.setData("text/plain", "https://exemple.fr/doc");
            node.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
        }"""
    )
    expect(page.locator(".block-textarea")).to_have_value("Voir <https://exemple.fr/doc>")
    page.keyboard.press("Enter")

    expect(page.locator(".blocks a.link-external")).to_have_attribute("href", "https://exemple.fr/doc")
    assert "Voir <https://exemple.fr/doc>" in wiki.corps("accueil/glossaire-metier.md")

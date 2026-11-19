"""Liens Obsidian : une page écrite dans Obsidian montre ses liens cliquables, barrés s'ils ne mènent nulle part, et
ses images incluses."""

from playwright.sync_api import expect

from tests.navigateur.test_images import PIXEL

PAGE = "accueil/glossaire-metier.md"


def test_obsidian_links_and_embedded_images_are_shown_like_the_others(wiki):
    wiki.ecrire(PAGE, "---\ntitle: Glossaire métier\n---\nVoir [[architecture|l'architecture]] et [[Inconnue]].\n\n![[pixel.png]]\n")
    (wiki.racine / "exemple1/wiki/accueil/glossaire-metier/pixel.png").parent.mkdir(exist_ok=True)
    (wiki.racine / "exemple1/wiki/accueil/glossaire-metier/pixel.png").write_bytes(PIXEL)

    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")

    expect(page.locator(".link-broken")).to_have_text("Inconnue")
    image = page.locator(".block-image img")
    assert image.evaluate("img => img.decode().then(() => img.naturalWidth)") == 1
    page.click("a.link-page:has-text(\"l'architecture\")")
    expect(page.locator("h1")).to_have_text("Architecture")

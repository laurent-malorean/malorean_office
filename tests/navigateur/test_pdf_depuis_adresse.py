"""« /pdf » : créer une page à partir de l'adresse d'un PDF."""

import json

from playwright.sync_api import expect

PAGE = "accueil/glossaire-metier.md"


def ouvrir_formulaire(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".blocks-end")
    expect(page.locator(".block-textarea")).to_be_focused()
    page.keyboard.type("/pdf")
    expect(page.locator(".slash-menu .slash-item")).to_have_count(1)
    expect(page.locator(".slash-menu .slash-item")).to_contain_text("PDF depuis une adresse")
    page.keyboard.press("Enter")
    expect(page.locator("[aria-label='Adresse du PDF']")).to_be_focused()
    return page


def test_the_address_and_the_title_are_sent_then_the_new_page_opens(wiki):
    page = ouvrir_formulaire(wiki)
    envoyes = []

    def repondre(route):
        envoyes.append(json.loads(route.request.post_data))
        route.fulfill(status=201, content_type="application/json", body='{"id": "accueil/listes", "title": "Listes"}')

    page.route("**/api/workspaces/exemple1/imports/accueil/glossaire-metier", repondre)
    page.keyboard.type("https://exemple.org/rapport.pdf")
    page.keyboard.press("Enter")
    expect(page.locator("[aria-label='Titre de la nouvelle page']")).to_be_focused()
    page.keyboard.type("Rapport 2026")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Listes")
    assert envoyes[0]["url"] == "https://exemple.org/rapport.pdf"
    assert envoyes[0]["title"] == "Rapport 2026"
    assert envoyes[0]["position"] == 2  # à l'endroit du « / », après les deux blocs de la page


def test_a_refused_address_is_explained_and_nothing_changes(wiki):
    page = ouvrir_formulaire(wiki)
    avant = wiki.fichier(PAGE)

    page.keyboard.type("http://127.0.0.1/secret.pdf")
    page.keyboard.press("Enter")
    page.keyboard.type("Secret")
    page.keyboard.press("Enter")

    expect(page.locator(".toast.error")).to_contain_text("réseau local")
    assert wiki.fichier(PAGE) == avant


def test_escape_closes_the_form(wiki):
    page = ouvrir_formulaire(wiki)
    avant = wiki.fichier(PAGE)

    page.keyboard.press("Escape")

    expect(page.locator("[aria-label='Adresse du PDF']")).to_have_count(0)
    assert wiki.fichier(PAGE) == avant


def test_the_page_shows_the_transcript_as_soon_as_it_is_ready(wiki):
    entete = "---\ntitle: Rapport\nsource: https://exemple.org/r.pdf\n---\n"
    wiki.ecrire("accueil/rapport.md", entete + "## Raw\n\n## Transcript\n\n_Transcription en cours…_\n")
    page = wiki.ouvrir("accueil/rapport", "Rapport")
    expect(page.locator(".blocks")).to_contain_text("Transcription en cours…")

    wiki.ecrire("accueil/rapport.md", entete + "## Raw\n\n## Transcript\n\nLe texte du PDF.\n")

    # Sans recharger la page.
    expect(page.locator(".blocks")).to_contain_text("Le texte du PDF.", timeout=8000)

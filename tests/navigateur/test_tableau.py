"""Tableau de texte : un tableau Markdown s'affiche en vrai tableau, le fichier reste intact."""

from playwright.sync_api import expect

TABLEAU = """---
title: Tableaux
---
Avant.

| Spécification ponctuelle | Connaissance capitalisable | Prix |
|---|:---:|---:|
| Décrire un formulaire classique | Définir les **composants** | 2 |
| Répéter une contrainte | Formaliser un invariant | 3 |

Après.
"""


def test_a_markdown_table_shows_as_a_table(wiki):
    wiki.ecrire("accueil/tableaux.md", TABLEAU)
    page = wiki.ouvrir("accueil/tableaux", "Tableaux")

    table = page.locator(".blocks table.block-table")
    expect(table.locator("thead th")).to_have_text(["Spécification ponctuelle", "Connaissance capitalisable", "Prix"])
    expect(table.locator("tbody tr")).to_have_count(2)
    expect(table.locator("tbody tr").first.locator("td")).to_have_text(["Décrire un formulaire classique", "Définir les composants", "2"])
    expect(table.locator("tbody tr").first.locator("td strong")).to_have_text("composants")
    expect(table.locator("thead th").nth(1)).to_have_css("text-align", "center")
    expect(table.locator("thead th").nth(2)).to_have_css("text-align", "right")


def test_showing_a_table_does_not_change_the_file(wiki):
    wiki.ecrire("accueil/tableaux.md", TABLEAU)
    page = wiki.ouvrir("accueil/tableaux", "Tableaux")
    expect(page.locator(".blocks table.block-table")).to_be_visible()

    assert wiki.fichier("accueil/tableaux.md") == TABLEAU


def test_clicking_a_table_edits_its_markdown_and_saves_it(wiki):
    wiki.ecrire("accueil/tableaux.md", TABLEAU)
    page = wiki.ouvrir("accueil/tableaux", "Tableaux")

    page.locator(".blocks table.block-table td").first.click()
    editeur = page.locator(".block-textarea")
    expect(editeur).to_have_value(
        "| Spécification ponctuelle | Connaissance capitalisable | Prix |\n|---|:---:|---:|\n"
        "| Décrire un formulaire classique | Définir les **composants** | 2 |\n| Répéter une contrainte | Formaliser un invariant | 3 |"
    )
    editeur.press("Control+End")
    page.keyboard.press("Enter")
    page.keyboard.type("| Ajouter | une ligne | 5 |")
    page.keyboard.press("Control+Enter")

    expect(page.locator(".blocks table.block-table tbody tr")).to_have_count(3)
    expect(page.locator(".blocks table.block-table tbody tr").nth(2).locator("td")).to_have_text(["Ajouter", "une ligne", "5"])
    assert wiki.fichier("accueil/tableaux.md") == TABLEAU.replace("| 3 |", "| 3 |\n| Ajouter | une ligne | 5 |")

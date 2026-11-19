"""Le type de page Kanban est retiré, le CRM le remplace : une ancienne page Kanban s'ouvre comme une page ordinaire, et le
menu « / » ne propose plus de tableau."""

from playwright.sync_api import expect

BOARD = "accueil/glossaire-metier/projet.md"


def test_a_former_board_opens_as_an_ordinary_page(wiki):
    wiki.ecrire(BOARD, "---\ntitle: Projet\ntype: kanban\n---\n## À faire\n\n### Préparer la démo\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Projet](glossaire-metier/projet.md)\n")

    page = wiki.ouvrir("accueil/glossaire-metier/projet", "Projet")

    expect(page.get_by_role("heading", name="Préparer la démo")).to_be_visible()
    expect(page.locator(".kanban-page")).to_have_count(0)

"""CRM : le CRM, une entreprise, une personne et un projet portent des tags (`tags: [a, b]` dans leur page), qu'on ajoute et retire sur
leur fiche ; sous la recherche des onglets Personnes, Entreprises et Projets, un bouton par tag filtre la liste."""

from playwright.sync_api import expect

from tests.navigateur.test_crm_ecran import JEAN, open_jean, saved

MARIE = "accueil/glossaire-metier/clients/personnes/marie-martin.md"


def test_a_tag_is_added_on_the_sheet_of_a_person_and_removed(wiki):
    page = open_jean(wiki)

    field = page.locator(".crm-fiche-tags").get_by_label("Ajouter un tag")
    field.fill("VIP")
    field.press("Enter")

    saved(wiki, JEAN, "tags: [VIP]\n")
    expect(page.locator(".crm-fiche-tags .kanban-tag")).to_contain_text("VIP")

    page.get_by_role("button", name="Retirer le tag VIP").click()
    saved(wiki, JEAN, "tags", present=False)


def test_a_tag_button_filters_the_people_tab(wiki):
    page = open_jean(wiki)
    wiki.ecrire(JEAN, wiki.fichier(JEAN).replace("type: crm-personne\n", "type: crm-personne\ntags: [VIP]\n"))
    wiki.ecrire(MARIE, "---\ntitle: Marie Martin\ntype: crm-personne\n---\n")
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")
    page.get_by_role("tab", name="Personnes").click()
    expect(page.locator(".crm-person-name")).to_have_text(["Jean Dupont", "Marie Martin"])

    page.get_by_role("group", name="Filtrer les personnes par tag").get_by_role("button", name="VIP").click()

    expect(page.locator(".crm-person-name")).to_have_text(["Jean Dupont"])

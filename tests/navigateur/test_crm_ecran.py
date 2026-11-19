"""CRM : « /crm » crée un CRM ; on y crée des personnes ; la fiche d'une personne a ses champs, ses notes et ses
actions (IN, OUT), en cours puis terminées ; une action s'ajoute, se modifie et se supprime dans une fenêtre."""

from datetime import date

from playwright.sync_api import expect

CRM = "accueil/glossaire-metier/clients.md"
JEAN = "accueil/glossaire-metier/clients/jean-dupont.md"
TODAY = date.today().isoformat()


def saved(wiki, path, wanted, present=True):
    """Attend que le fichier contienne (ou plus) ce texte : l'enregistrement suit chaque geste."""
    for _ in range(50):
        if (wanted in wiki.fichier(path)) == present:
            return
        wiki.page.wait_for_timeout(100)
    assert (wanted in wiki.fichier(path)) == present, wiki.fichier(path)


def with_crm(wiki):
    wiki.ecrire(CRM, "---\ntitle: Clients\ntype: crm\n---\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Clients](glossaire-metier/clients.md)\n")


def open_jean(wiki, actions=""):
    with_crm(wiki)
    wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\n---\n## Actions\n" + actions)
    return wiki.ouvrir("accueil/glossaire-metier/clients/jean-dupont", "Jean Dupont")


def test_crm_command_creates_a_crm(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".blocks-end")
    page.keyboard.type("/crm")
    page.keyboard.press("Enter")
    page.get_by_label("Nom du CRM").fill("Clients")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Clients")
    expect(page.get_by_role("button", name="Nouvelle personne")).to_be_visible()
    assert "type: crm" in wiki.fichier(CRM)


def test_a_person_is_created_from_the_crm_then_listed_and_found(wiki):
    with_crm(wiki)
    wiki.ecrire("accueil/glossaire-metier/clients/marie-martin.md", "---\ntitle: Marie Martin\ntype: crm-personne\n---\n## Actions\n")
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")

    page.get_by_role("button", name="Nouvelle personne").click()
    page.get_by_label("Prénom et nom").fill("Jean Dupont")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Jean Dupont")
    assert "type: crm-personne" in wiki.fichier(JEAN)
    page.get_by_role("link", name="Clients").first.click()
    expect(page.locator(".crm-person-name")).to_have_text(["Jean Dupont", "Marie Martin"])
    page.get_by_label("Rechercher une personne").fill("mar")
    expect(page.locator(".crm-person-name")).to_have_text(["Marie Martin"])


def test_an_in_action_is_added_todo_and_listed_in_progress(wiki):
    page = open_jean(wiki)

    page.get_by_role("button", name="Nouvelle action IN").click()
    page.get_by_label("Titre de l'action").fill("Demande de devis")
    page.get_by_label("Titre de l'action").press("Enter")

    saved(wiki, JEAN, f"### {TODAY} · IN · TODO · Demande de devis\n<!-- auteur: testeur · entreprise: NODATA -->")
    expect(page.locator(".crm-open .crm-action-line")).to_have_text([f"{TODAY} · IN · TODO · Demande de devis"])


def test_an_out_action_is_done_unless_another_status_is_chosen(wiki):
    page = open_jean(wiki)

    page.get_by_role("button", name="Nouvelle action OUT").click()
    expect(page.get_by_label("Statut")).to_have_value("Done")
    page.get_by_label("Statut").select_option("WaitingFor")
    page.get_by_label("Canal").select_option("e-mail")
    page.get_by_label("Titre de l'action").fill("Livre blanc envoyé")
    page.get_by_label("Description").fill("Version **2026**.")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, JEAN, f"### {TODAY} · OUT · WaitingFor · Livre blanc envoyé\n<!-- canal: e-mail · auteur: testeur · entreprise: NODATA -->\nVersion **2026**.")


def test_an_action_changes_status_and_goes_to_the_closed_ones(wiki):
    page = open_jean(wiki, "\n### 2026-10-20 · IN · TODO · Demande de devis\n<!-- auteur: marie · entreprise: NODATA -->\n")
    expect(page.locator(".crm-open .crm-action-line")).to_have_text(["2026-10-20 · IN · TODO · Demande de devis"])
    expect(page.locator(".crm-open .crm-action")).to_have_class("crm-action late")

    page.locator(".crm-action").first.click()
    page.get_by_label("Statut").select_option("Done")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, JEAN, "### 2026-10-20 · IN · Done · Demande de devis\n<!-- auteur: marie · entreprise: NODATA -->")
    expect(page.locator(".crm-closed .crm-action-line")).to_have_text(["2026-10-20 · IN · Done · Demande de devis"])
    expect(page.locator(".crm-open .crm-action")).to_have_count(0)


def test_an_action_is_deleted_after_confirmation(wiki):
    page = open_jean(wiki, "\n### 2026-10-20 · OUT · Done · Appel\n")

    page.locator(".crm-action").first.click()
    page.get_by_role("button", name="Supprimer l'action").click()
    page.locator("dialog.confirm").get_by_role("button", name="Supprimer").click()

    saved(wiki, JEAN, "### 2026-10-20", present=False)
    expect(page.locator(".crm-action")).to_have_count(0)


def test_fields_and_notes_are_edited_on_the_person(wiki):
    page = open_jean(wiki)

    page.get_by_role("button", name="Fonction").click()
    page.get_by_label("Fonction").fill("Acheteur")
    page.keyboard.press("Enter")
    saved(wiki, JEAN, "fonction: Acheteur")

    page.get_by_role("button", name="Modifier les notes").click()
    page.get_by_role("textbox", name="Notes").fill("Appeler le **matin**.")
    page.get_by_role("button", name="Enregistrer les notes").click()
    saved(wiki, JEAN, "---\nAppeler le **matin**.\n\n## Actions\n")
    expect(page.locator(".crm-notes strong")).to_have_text("matin")

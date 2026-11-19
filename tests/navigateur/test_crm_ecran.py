"""CRM : « /crm » crée un CRM ; on y crée des personnes ; la fiche d'une personne a ses champs, ses notes et ses
actions (IN, OUT), en cours puis terminées ; une action (une page du dossier des actions) s'ajoute, se modifie et va à
la corbeille depuis une fenêtre, qui ouvre aussi sa page ; la page du CRM montre le Kanban des actions."""

import colorsys
import re
from datetime import date, timedelta

from playwright.sync_api import expect

from tests.fakes import FIXED_DAY

CRM = "accueil/glossaire-metier/clients.md"
JEAN = "accueil/glossaire-metier/clients/personnes/jean-dupont.md"
ACTIONS = "accueil/glossaire-metier/clients/actions"
DAY = date.fromisoformat(FIXED_DAY)  # le jour du navigateur et du serveur de test (conftest)
TODAY = FIXED_DAY


def saved(wiki, path, wanted, present=True):
    """Attend que le fichier contienne (ou plus) ce texte : l'enregistrement suit chaque geste."""
    for _ in range(50):
        if wiki_has(wiki, path, wanted) == present:
            return
        wiki.page.wait_for_timeout(100)
    assert wiki_has(wiki, path, wanted) == present


def wiki_has(wiki, path, wanted):
    try:
        return wanted in wiki.fichier(path)
    except FileNotFoundError:
        return False


def with_crm(wiki):
    wiki.ecrire(CRM, "---\ntitle: Clients\ntype: crm\n---\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Clients](glossaire-metier/clients.md)\n")


def action_file(title, direction, status, day, author="marie"):
    return (f"---\ntitle: {title}\ntype: crm-action\npersonne: '[[jean-dupont]]'\nsens: {direction}\nstatut: {status}\n"
            f"date: '{day}'\ncanal:\nauteur: {author}\nentreprise: NODATA\n---\n")


def open_jean(wiki, *actions):
    """La fiche de Jean ; actions : (nom de la page, titre, sens, statut, date)."""
    with_crm(wiki)
    wiki.ecrire("accueil/glossaire-metier/clients/personnes.md", "---\ntitle: Personnes\ntype: crm-dossier\n---\n")
    wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\n---\n")
    if actions:
        wiki.ecrire(f"{ACTIONS}.md", "---\ntitle: Actions\ntype: crm-dossier\n---\n")
    for name, *fields in actions:
        wiki.ecrire(f"{ACTIONS}/{name}.md", action_file(*fields))
    return wiki.ouvrir("accueil/glossaire-metier/clients/personnes/jean-dupont", "Jean Dupont")


DEVIS = ("devis", "Demande de devis", "IN", "TODO", "2026-10-20")


def test_crm_command_creates_a_crm(wiki):
    page = wiki.ouvrir("accueil/glossaire-metier", "Glossaire métier")
    page.click(".blocks-end")
    page.keyboard.type("/crm")
    page.keyboard.press("Enter")
    page.get_by_label("Nom du CRM").fill("Clients")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Clients")
    expect(page.get_by_role("tab", name="Kanban")).to_have_attribute("aria-selected", "true")
    assert "type: crm" in wiki.fichier(CRM)


def test_a_person_is_created_from_the_crm_then_listed_and_found(wiki):
    open_jean(wiki)
    wiki.ecrire("accueil/glossaire-metier/clients/personnes/jean-dupont.md", "---\ntitle: Jean Dupont\ntype: crm-personne\n---\n")
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")

    page.get_by_role("tab", name="Personnes").click()
    page.get_by_role("button", name="Nouvelle personne").click()
    page.get_by_label("Prénom et nom").fill("Marie Martin")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Marie Martin")
    assert "type: crm-personne" in wiki.fichier("accueil/glossaire-metier/clients/personnes/marie-martin.md")
    page.locator(".crm-company").get_by_role("link", name="Clients").click()
    page.get_by_role("tab", name="Personnes").click()
    expect(page.locator(".crm-person-name")).to_have_text(["Jean Dupont", "Marie Martin"])
    page.get_by_label("Rechercher une personne").fill("mar")
    expect(page.locator(".crm-person-name")).to_have_text(["Marie Martin"])


def test_an_in_action_is_added_todo_as_a_page_and_listed_in_progress(wiki):
    page = open_jean(wiki)

    page.get_by_role("button", name="Nouvelle action IN").click()
    page.get_by_label("Titre de l'action").fill("Demande de devis")
    page.get_by_label("Titre de l'action").press("Enter")

    saved(wiki, f"{ACTIONS}/{TODAY}-demande-de-devis.md", "personne: '[[jean-dupont]]'\nsens: IN\nstatut: TODO\n")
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

    saved(wiki, f"{ACTIONS}/{TODAY}-livre-blanc-envoye.md",
          f"sens: OUT\nstatut: WaitingFor\ndate: '{TODAY}'\ncanal: e-mail\nauteur: testeur\nentreprise: NODATA\n---\nVersion **2026**.\n")


def test_an_action_changes_status_and_goes_to_the_closed_ones(wiki):
    page = open_jean(wiki, DEVIS)
    expect(page.locator(".crm-open .crm-action-line")).to_have_text(["2026-10-20 · IN · TODO · Demande de devis"])
    expect(page.locator(".crm-open .crm-action")).to_have_class("crm-action late")

    page.locator(".crm-action").first.click()
    page.get_by_label("Statut").select_option("Done")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, f"{ACTIONS}/devis.md", "statut: Done\n")
    expect(page.locator(".crm-closed .crm-action-line")).to_have_text(["2026-10-20 · IN · Done · Demande de devis"])
    expect(page.locator(".crm-open .crm-action")).to_have_count(0)


def test_an_action_goes_to_the_trash_after_confirmation(wiki):
    page = open_jean(wiki, DEVIS)

    page.locator(".crm-action").first.click()
    page.get_by_role("button", name="Supprimer l'action").click()
    page.locator("dialog.confirm").get_by_role("button", name="Supprimer").click()

    expect(page.locator(".crm-action")).to_have_count(0)
    assert not (wiki.racine / "exemple1/wiki" / ACTIONS / "devis.md").exists()


def test_the_page_of_an_action_opens_from_its_window(wiki):
    page = open_jean(wiki, DEVIS)

    page.locator(".crm-action").first.click()
    page.get_by_role("link", name="Ouvrir la page de l'action").click()

    expect(page.locator("h1")).to_have_text("Demande de devis")


def test_fields_and_notes_are_edited_on_the_person(wiki):
    page = open_jean(wiki)

    page.get_by_role("button", name="Fonction").click()
    page.get_by_label("Fonction").fill("Acheteur")
    page.keyboard.press("Enter")
    saved(wiki, JEAN, "fonction: Acheteur")

    page.get_by_role("button", name="Modifier les notes").click()
    page.get_by_role("textbox", name="Notes").fill("Appeler le **matin**.")
    page.get_by_role("button", name="Enregistrer les notes").click()
    saved(wiki, JEAN, "---\nAppeler le **matin**.\n")
    expect(page.locator(".crm-notes strong")).to_have_text("matin")


def board_column(page, status):
    return page.locator(".crm-board .kanban-column").filter(has=page.locator(".kanban-column-title", has_text=status))


def open_board(wiki):
    open_jean(wiki, DEVIS, ("ancien", "Appel ancien", "OUT", "Done", "2020-01-01"))
    return wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")


def test_the_crm_shows_its_actions_in_a_kanban_by_status(wiki):
    page = open_board(wiki)

    expect(page.locator(".crm-board .kanban-column-title")).to_have_text(["TODO", "Progress", "WaitingFor", "Done", "Cancel"])
    expect(board_column(page, "TODO").locator(".crm-card-title")).to_have_text(["Demande de devis"])
    expect(board_column(page, "TODO").locator(".crm-card-person")).to_have_text(["Jean Dupont · NODATA"])
    expect(board_column(page, "Done").locator(".kanban-card")).to_have_count(1)
    expect(board_column(page, "Done").get_by_role("button", name=re.compile("Voir tout"))).to_have_count(0)  # moins de 10


def test_dragging_an_action_to_another_column_changes_its_status(wiki):
    page = open_board(wiki)

    board_column(page, "TODO").locator(".kanban-card").drag_to(board_column(page, "WaitingFor").locator(".kanban-cards"))

    saved(wiki, f"{ACTIONS}/devis.md", "statut: WaitingFor\n")
    expect(board_column(page, "WaitingFor").locator(".crm-card-title")).to_have_text(["Demande de devis"])


def test_an_action_dropped_anywhere_on_a_column_takes_its_status(wiki):
    page = open_board(wiki)

    board_column(page, "TODO").locator(".kanban-card").drag_to(board_column(page, "WaitingFor").locator(".kanban-column-header"))

    saved(wiki, f"{ACTIONS}/devis.md", "statut: WaitingFor\n")
    expect(board_column(page, "WaitingFor").locator(".crm-card-title")).to_have_text(["Demande de devis"])


def test_an_action_of_the_kanban_opens_in_its_window(wiki):
    page = open_board(wiki)

    board_column(page, "TODO").locator(".kanban-card").click()
    page.get_by_label("Titre de l'action").fill("Devis pour 3 postes")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, f"{ACTIONS}/devis.md", "title: Devis pour 3 postes\n")
    expect(board_column(page, "TODO").locator(".crm-card-title")).to_have_text(["Devis pour 3 postes"])


def test_the_tab_row_shows_how_many_actions_are_open(wiki):
    page = open_board(wiki)

    # son action TODO date du 20 octobre : une pastille « à faire » en retard, une pastille « en cours » vide
    expect(page.locator(".crm-open-count")).to_have_text(["1 action à faire · 1 en retard", "0 action en cours"])
    expect(page.get_by_role("tab", name="Kanban")).to_have_attribute("aria-selected", "true")
    expect(page.locator(".crm-board")).to_be_visible()
    expect(page.locator(".crm-people")).to_be_hidden()


def test_a_person_shows_its_open_actions_and_unfolds_its_actions(wiki):
    page = open_board(wiki)

    page.get_by_role("tab", name="Personnes").click()
    expect(page.locator(".crm-board")).to_be_hidden()
    expect(page.locator(".crm-person-open")).to_have_text(["1 en cours"])

    page.get_by_role("button", name="Déplier Jean Dupont").click()
    expect(page.locator(".crm-person-actions .crm-action-line")).to_have_text([
        "2026-10-20 · IN · TODO · Demande de devis", "2020-01-01 · OUT · Done · Appel ancien",
    ])

    page.locator(".crm-person-actions .crm-action").first.click()
    page.get_by_label("Statut").select_option("Done")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, f"{ACTIONS}/devis.md", "statut: Done\n")
    expect(page.locator(".crm-open-count")).to_have_text(["0 action à faire", "0 action en cours"])
    expect(page.locator(".crm-person-open")).to_have_text(["0 en cours"])
    expect(page.locator(".crm-person-actions .crm-action-line")).to_have_count(2)  # toujours dépliée


def test_an_action_is_created_from_a_column_of_the_kanban_with_its_status(wiki):
    page = open_board(wiki)

    board_column(page, "WaitingFor").get_by_role("button", name="Ajouter une action").click()
    page.get_by_role("button", name="Plus de détails").click()
    expect(page.get_by_label("Statut")).to_have_value("WaitingFor")
    page.get_by_label("Personne", exact=True).select_option(label="Jean Dupont")
    page.get_by_label("Titre de l'action").fill("Relance par e-mail")
    page.get_by_label("Titre de l'action").press("Enter")

    saved(wiki, f"{ACTIONS}/{TODAY}-relance-par-e-mail.md", "personne: '[[jean-dupont]]'\nsens: OUT\nstatut: WaitingFor\n")
    expect(board_column(page, "WaitingFor").locator(".crm-card-title")).to_have_text(["Relance par e-mail"])


def test_an_in_action_created_from_a_column_is_born_todo(wiki):
    page = open_board(wiki)

    board_column(page, "Progress").get_by_role("button", name="Ajouter une action").click()
    page.get_by_role("button", name="Plus de détails").click()
    page.get_by_role("button", name="← IN").click()
    expect(page.get_by_label("Statut")).to_have_value("TODO")
    page.get_by_label("Personne", exact=True).select_option(label="Jean Dupont")
    page.get_by_label("Titre de l'action").fill("Appel entrant")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, f"{ACTIONS}/{TODAY}-appel-entrant.md", "sens: IN\nstatut: TODO\n")


def test_without_a_person_chosen_nothing_is_created(wiki):
    page = open_board(wiki)

    board_column(page, "TODO").get_by_role("button", name="Ajouter une action").click()
    page.get_by_role("button", name="Plus de détails").click()
    page.get_by_label("Personne", exact=True).select_option(label="— Choisir —")  # la fenêtre propose celle de la ligne rapide
    page.get_by_label("Titre de l'action").fill("Sans personne")
    page.get_by_role("button", name="Enregistrer l'action").click()

    expect(page.get_by_label("Personne", exact=True)).to_be_focused()
    assert not (wiki.racine / "exemple1/wiki" / ACTIONS / f"{TODAY}-sans-personne.md").exists()


# --- Entreprises (livrable 48) ---

ACME = "accueil/glossaire-metier/clients/entreprises/acme.md"


def with_acme(wiki):
    wiki.ecrire("accueil/glossaire-metier/clients/entreprises.md", "---\ntitle: Entreprises\ntype: crm-dossier\n---\n")
    wiki.ecrire(ACME, "---\ntitle: Acme\ntype: crm-entreprise\nsecteur: Industrie\n---\n")


def test_a_company_is_created_from_the_companies_tab(wiki):
    open_jean(wiki)
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")

    page.get_by_role("tab", name="Entreprises").click()
    expect(page.locator(".crm-company-name")).to_have_text(["NODATA"])
    expect(page.locator(".crm-company-people")).to_have_text(["1 personne"])
    page.get_by_role("button", name="Nouvelle entreprise").click()
    page.get_by_label("Nom de l'entreprise").fill("Acme")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Acme")
    assert "type: crm-entreprise" in wiki.fichier(ACME)


def test_a_person_is_created_from_its_company_then_listed_there(wiki):
    open_jean(wiki)
    with_acme(wiki)
    page = wiki.ouvrir("accueil/glossaire-metier/clients/entreprises/acme", "Acme")
    expect(page.get_by_role("button", name="Secteur")).to_have_text("Industrie")

    page.get_by_role("button", name="Nouvelle personne").click()
    page.get_by_label("Prénom et nom").fill("Marie Martin")
    page.keyboard.press("Enter")

    expect(page.locator("h1")).to_have_text("Marie Martin")
    marie = wiki.fichier("accueil/glossaire-metier/clients/personnes/marie-martin.md")
    assert f"entreprise: '[[acme]]'\nparcours: ['[[acme]] · {TODAY} →']" in marie
    expect(page.locator(".crm-company").get_by_role("link", name="Acme")).to_be_visible()


def test_a_person_changes_company_and_its_career_shows(wiki):
    page = open_jean(wiki)
    with_acme(wiki)
    page.reload()

    page.get_by_role("button", name="Changer d'entreprise").click()
    page.get_by_label("Entreprise", exact=True).select_option(label="Acme")
    page.get_by_label("Date du changement").fill("2026-01-05")
    page.get_by_role("button", name="Valider le changement").click()

    saved(wiki, JEAN, "entreprise: '[[acme]]'\nparcours: ['[[acme]] · 2026-01-05 →']")
    expect(page.locator(".crm-career li")).to_have_text(["Acme · 2026-01-05 →"])


def test_the_company_sheet_shows_its_people_their_actions_and_former_contacts(wiki):
    with_crm(wiki)
    with_acme(wiki)
    wiki.ecrire("accueil/glossaire-metier/clients/personnes.md", "---\ntitle: Personnes\ntype: crm-dossier\n---\n")
    wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\nentreprise: '[[acme]]'\n---\n")
    wiki.ecrire("accueil/glossaire-metier/clients/personnes/marie.md",
                "---\ntitle: Marie\ntype: crm-personne\nparcours: ['[[acme]] · 2020-01-01 → 2025-01-01']\n---\n")
    wiki.ecrire(f"{ACTIONS}.md", "---\ntitle: Actions\ntype: crm-dossier\n---\n")
    wiki.ecrire(f"{ACTIONS}/devis.md", action_file("Demande de devis", "IN", "TODO", "2026-10-20").replace("entreprise: NODATA", "entreprise: acme"))
    page = wiki.ouvrir("accueil/glossaire-metier/clients/entreprises/acme", "Acme")

    expect(page.locator(".crm-company-people-list .crm-company-person-name")).to_have_text(["Jean Dupont"])
    expect(page.locator(".crm-company-people-list .crm-action-line")).to_have_text(["2026-10-20 · IN · TODO · Demande de devis"])
    page.locator(".crm-company-people-list .crm-action").first.click()
    expect(page.get_by_label("Titre de l'action")).to_have_value("Demande de devis")
    page.get_by_role("button", name="Fermer").click()
    page.get_by_text("Anciennes personnes (1)").click()
    expect(page.locator(".crm-former .crm-company-person-name")).to_have_text(["Marie"])


def test_a_known_email_is_reported_on_the_person(wiki):
    open_jean(wiki)
    wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\nemail: jean@acme.fr\n---\n")
    wiki.ecrire("accueil/glossaire-metier/clients/personnes/doublon.md", "---\ntitle: Jean Doublon\ntype: crm-personne\nemail: jean@acme.fr\n---\n")
    page = wiki.ouvrir("accueil/glossaire-metier/clients/personnes/jean-dupont", "Jean Dupont")

    expect(page.locator(".crm-warning")).to_contain_text("Même e-mail que Jean Doublon")


# --- Gestes sur plusieurs fichiers (livrable 49) ---


def test_a_deleted_company_sends_its_people_to_nodata(wiki):
    with_crm(wiki)
    with_acme(wiki)
    wiki.ecrire("accueil/glossaire-metier/clients/personnes.md", "---\ntitle: Personnes\ntype: crm-dossier\n---\n")
    wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\nentreprise: '[[acme]]'\nparcours: ['[[acme]] · 2024-01-10 →']\n---\n")
    page = wiki.ouvrir("accueil/glossaire-metier/clients/entreprises/acme", "Acme")
    messages = []
    page.on("dialog", lambda dialog: messages.append(dialog.message))

    page.click("#delete-button")

    saved(wiki, JEAN, f"parcours: ['[[acme]] · 2024-01-10 → {TODAY}']")
    assert "entreprise:" not in wiki.fichier(JEAN)
    assert "personnes passeront à NODATA" in messages[0]
    page.get_by_role("tab", name="Entreprises").click()
    expect(page.locator(".crm-company-name")).to_have_text(["NODATA"])


def open_board_with_deadlines(wiki):
    """Des actions à toutes les échéances : en retard de 3 jours, de 1 jour, aujourd'hui, demain, et deux terminées."""
    day = DAY
    ago = lambda days: (day - timedelta(days=days)).isoformat()
    open_jean(
        wiki,
        ("retard", "Relancer Acme", "OUT", "TODO", ago(3)),
        ("hier", "Rappeler", "OUT", "TODO", ago(1)),
        ("aujourdhui", "Envoyer le devis", "OUT", "Progress", TODAY),
        ("demain", "Préparer la démo", "OUT", "TODO", (day + timedelta(days=1)).isoformat()),
        ("fait", "Appel passé", "OUT", "Done", ago(10)),
        ("annule", "Rendez-vous annulé", "OUT", "Cancel", ago(10)),
    )
    return wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")


def test_a_late_action_says_how_many_days_late_and_one_due_today_says_so(wiki):
    page = open_board_with_deadlines(wiki)
    todo = board_column(page, "TODO")

    late = todo.locator(".crm-card", has_text="Relancer Acme")
    expect(late.locator(".crm-card-badge")).to_have_text("En retard de 3 jours")
    expect(late).to_have_class(re.compile(r"\blate\b"))
    expect(todo.locator(".crm-card", has_text="Rappeler").locator(".crm-card-badge")).to_have_text("En retard de 1 jour")

    due = board_column(page, "Progress").locator(".crm-card")
    expect(due.locator(".crm-card-badge")).to_have_text("À faire aujourd'hui")
    expect(due).to_have_class(re.compile(r"\btoday\b"))
    expect(due).not_to_have_class(re.compile(r"\blate\b"))


def test_tomorrows_and_finished_actions_carry_no_flag_but_their_date(wiki):
    page = open_board_with_deadlines(wiki)

    tomorrow = board_column(page, "TODO").locator(".crm-card", has_text="Préparer la démo")
    expect(tomorrow.locator(".crm-card-badge")).to_have_count(0)
    expect(tomorrow.locator(".crm-card-date")).to_contain_text((DAY + timedelta(days=1)).isoformat())
    for status in ("Done", "Cancel"):
        expect(board_column(page, status).locator(".crm-card-badge")).to_have_count(0)
        expect(board_column(page, status).locator(".crm-card.late")).to_have_count(0)


def test_each_column_counts_its_late_actions_and_the_banner_counts_them_all(wiki):
    page = open_board_with_deadlines(wiki)

    expect(board_column(page, "TODO").locator(".crm-late-count")).to_have_text("2")
    expect(board_column(page, "Progress").locator(".crm-late-count")).to_have_count(0)
    expect(board_column(page, "Done").locator(".crm-late-count")).to_have_count(0)
    expect(page.locator(".crm-open-count")).to_have_text(["3 actions à faire · 2 en retard", "1 action en cours"])


def hue_and_saturation(page, locator):
    """La teinte (0 à 360°) et la saturation (0 à 1) du fond d'un élément."""
    red, green, blue = map(int, re.findall(r"\d+", locator.evaluate("e => getComputedStyle(e).backgroundColor"))[:3])
    hue, _, saturation = colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)
    return hue * 360, saturation


def test_the_late_flag_is_a_vivid_red_and_the_due_today_flag_an_amber(wiki):
    """Le plus urgent doit être le plus rouge : un retard terne à côté d'un orange vif se lirait comme moins grave."""
    page = open_board_with_deadlines(wiki)

    late_hue, late_saturation = hue_and_saturation(page, page.locator(".crm-card-badge.late").first)
    due_hue, _ = hue_and_saturation(page, page.locator(".crm-card-badge.today").first)
    count_hue, count_saturation = hue_and_saturation(page, page.locator(".crm-late-count").first)

    assert late_hue < 10 or late_hue > 350  # rouge
    assert late_saturation > 0.7  # franc
    assert 30 <= due_hue <= 50  # ambre, nettement plus jaune que le rouge
    assert (count_hue < 10 or count_hue > 350) and count_saturation > 0.7  # le chiffre des colonnes est du même rouge


def test_a_person_sheet_flags_late_and_due_today_actions_with_the_same_flags(wiki):
    day = DAY
    page = open_jean(
        wiki,
        ("retard", "Relancer Acme", "OUT", "TODO", (day - timedelta(days=3)).isoformat()),
        ("aujourdhui", "Envoyer le devis", "OUT", "Progress", TODAY),
        ("fait", "Appel passé", "OUT", "Done", (day - timedelta(days=10)).isoformat()),
    )

    late = page.locator(".crm-action", has_text="Relancer Acme")
    expect(late.locator(".crm-action-badge")).to_have_text("En retard de 3 jours")
    expect(late.locator(".crm-action-line")).to_contain_text((day - timedelta(days=3)).isoformat())  # la ligne garde sa date
    due = page.locator(".crm-action", has_text="Envoyer le devis")
    expect(due.locator(".crm-action-badge")).to_have_text("À faire aujourd'hui")
    expect(page.locator(".crm-action", has_text="Appel passé").locator(".crm-action-badge")).to_have_count(0)


def test_the_companies_tab_has_a_search_and_its_new_company_button_on_the_right(wiki):
    wiki.ecrire("accueil/glossaire-metier/clients.md", "---\ntitle: Clients\ntype: crm\n---\n")
    wiki.ecrire("accueil/glossaire-metier/clients/entreprises.md", "---\ntitle: Entreprises\ntype: crm-dossier\n---\n")
    wiki.ecrire(ACME, "---\ntitle: Acme\ntype: crm-entreprise\n---\n")
    wiki.ecrire("accueil/glossaire-metier/clients/entreprises/globex.md", "---\ntitle: Globex\ntype: crm-entreprise\n---\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Clients](glossaire-metier/clients.md)\n")
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")
    page.get_by_role("tab", name="Entreprises").click()

    search = page.get_by_label("Rechercher une entreprise")
    button = page.get_by_role("button", name="Nouvelle entreprise")
    assert search.bounding_box()["x"] < button.bounding_box()["x"]
    search.fill("glo")
    expect(page.locator(".crm-company-name")).to_have_text(["Globex"])


def test_the_action_window_is_a_side_panel_on_the_right_with_a_tall_description(wiki):
    page = open_jean(wiki)
    page.set_viewport_size({"width": 1400, "height": 900})
    page.get_by_role("button", name="Nouvelle action IN").click()

    box = page.locator("dialog.crm-dialog").bounding_box()
    assert box["x"] + box["width"] == 1400  # collé au bord droit
    assert box["y"] == 0 and box["height"] == 900  # sur toute la hauteur
    assert 500 <= box["width"] <= 700
    assert page.get_by_label("Description").bounding_box()["height"] >= 150  # 5 lignes + 50 %



def _column_widths(page):
    expect(page.locator(".crm-board .kanban-column")).to_have_count(5)
    return [round(box["width"]) for box in (c.bounding_box() for c in page.locator(".crm-board .kanban-column").all())]


def test_kanban_columns_keep_their_laptop_width_when_the_screen_is_small(wiki):
    page = open_board(wiki)
    page.set_viewport_size({"width": 1000, "height": 700})
    assert set(_column_widths(page)) == {272}


def test_kanban_columns_grow_up_to_twice_their_width_on_a_wide_screen_without_overflowing(wiki):
    page = open_board(wiki)
    page.set_viewport_size({"width": 2100, "height": 700})  # de la place, sans aller jusqu'au double
    widths = _column_widths(page)
    assert all(272 < w < 544 for w in widths)
    assert page.evaluate("document.documentElement.scrollWidth") <= 2100

    page.set_viewport_size({"width": 3000, "height": 700})
    assert all(500 <= w <= 544 for w in _column_widths(page))  # jamais plus du double


def _spy_on_the_clipboard(page):
    page.evaluate("Object.defineProperty(navigator, 'clipboard', { value: { writeText: async (text) => (window.copied = text) } })")


def test_the_action_panel_copies_the_email_of_its_person(wiki):
    page = open_board(wiki)
    wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\nemail: jean@acme.fr\n---\n")
    page.reload()
    _spy_on_the_clipboard(page)

    page.locator(".kanban-card").first.click()
    page.get_by_role("button", name="Copier l'e-mail").click()

    assert page.evaluate("window.copied") == "jean@acme.fr"
    expect(page.get_by_text("E-mail copié.")).to_be_visible()


def test_the_action_panel_has_no_copy_link_for_a_person_without_email(wiki):
    page = open_board(wiki)

    page.locator(".kanban-card").first.click()

    expect(page.get_by_role("link", name="Jean Dupont")).to_be_visible()
    expect(page.get_by_role("button", name="Copier l'e-mail")).to_have_count(0)


def test_an_action_has_checklists_like_a_kanban_card(wiki):
    page = open_board(wiki)
    page.locator(".kanban-card").first.click()
    panel = page.locator("dialog.crm-dialog")

    panel.get_by_role("button", name="Ajouter une checklist").click()
    panel.get_by_label("Nom de la checklist").fill("Préparation")
    panel.get_by_label("Nom de la checklist").press("Enter")
    panel.get_by_role("button", name="Ajouter un élément").click()
    panel.get_by_label("Nouvel élément").fill("Chiffrer")
    panel.get_by_label("Nouvel élément").press("Enter")
    panel.get_by_label("Nouvel élément").fill("Relire")
    panel.get_by_label("Nouvel élément").press("Enter")
    panel.get_by_label("Nouvel élément").press("Escape")
    panel.get_by_role("checkbox", name="Chiffrer").check()
    expect(panel.locator(".kanban-progress")).to_have_text("50 %")
    panel.get_by_role("button", name="Enregistrer l'action").click()

    expect(page.locator(".kanban-card").first.locator(".kanban-badge-checklist")).to_have_text("1/2")  # comme sur une carte de Kanban
    file = wiki.fichier(f"{ACTIONS}/{DEVIS[0]}.md")
    assert "#### Checklist : Préparation\n- [x] Chiffrer\n- [ ] Relire" in file

    page.locator(".kanban-card").first.click()  # rouverte : les cases sont retrouvées
    expect(panel.get_by_role("checkbox", name="Chiffrer")).to_be_checked()
    expect(panel.get_by_role("checkbox", name="Relire")).not_to_be_checked()


def test_the_companies_tab_is_a_tree_company_then_people_then_open_actions(wiki):
    yesterday = (DAY - timedelta(days=1)).isoformat()
    open_jean(wiki, ("a-vieille", "Relance", "IN", "TODO", "2020-01-01"), ("b-hier", "Rappel", "OUT", "Progress", yesterday),
              ("c-jour", "Appel", "OUT", "TODO", TODAY), ("d-finie", "Envoi", "OUT", "Done", yesterday))
    with_acme(wiki)
    wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\nentreprise: '[[acme]]'\n---\n")
    for name in ("a-vieille", "b-hier", "c-jour", "d-finie"):
        wiki.ecrire(f"{ACTIONS}/{name}.md", wiki.fichier(f"{ACTIONS}/{name}.md").replace("entreprise: NODATA", "entreprise: '[[acme]]'"))
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")
    page.get_by_role("tab", name="Entreprises").click()

    company = page.locator(".crm-company-node").filter(has_text="Acme")
    expect(company.locator(".crm-urgency.late")).to_have_text("2 en retard")
    expect(company.locator(".crm-urgency.today")).to_have_text("1 aujourd'hui")
    expect(page.locator(".crm-companies .crm-person-name")).to_have_count(0)

    page.get_by_role("button", name="Déplier Acme").click()
    expect(page.locator(".crm-companies .crm-person-name")).to_have_text(["Jean Dupont"])
    expect(company.locator(".crm-urgency.late").first).to_have_text("2 en retard")
    expect(page.locator(".crm-companies .crm-action-line")).to_have_count(0)

    page.get_by_role("button", name="Déplier Jean Dupont").click()
    expect(page.locator(".crm-companies .crm-action-line")).to_have_text([
        re.compile("Relance"), re.compile("Rappel"), re.compile("Appel")])
    expect(page.locator(".crm-companies .crm-action.late")).to_have_count(2)
    expect(page.locator(".crm-companies .crm-action.today")).to_have_count(1)


def test_done_shows_its_ten_most_recent_then_a_page_lists_them_all(wiki):
    days = [(DAY - timedelta(days=i)).isoformat() for i in range(12)]
    open_jean(wiki, *[(f"fait-{i}", f"Fait {i}", "OUT", "Done", day) for i, day in enumerate(days)])
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")

    done = board_column(page, "Done")
    expect(done.locator(".kanban-card")).to_have_count(10)
    expect(done.locator(".crm-card-title").first).to_have_text("Fait 0")  # la plus récente en haut
    expect(done.locator(".kanban-count")).to_have_text("12")
    done.get_by_role("button", name="Voir tout (12)").click()

    expect(page.get_by_role("heading", name="Done · 12 actions")).to_be_visible()
    expect(page.locator(".crm-status-page .crm-action")).to_have_count(12)
    page.get_by_role("button", name="← Kanban").click()
    expect(page.locator(".crm-board")).to_be_visible()


def test_my_day_lists_the_late_and_due_today_actions_of_the_crms(wiki):
    yesterday = (DAY - timedelta(days=1)).isoformat()
    open_jean(wiki, ("a-hier", "Rappel", "OUT", "Progress", yesterday), ("b-jour", "Appel", "OUT", "TODO", TODAY),
              ("c-finie", "Envoi", "OUT", "Done", yesterday))
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")

    page.click("#day-link")

    expect(page.locator("h1")).to_have_text("Ma journée")
    expect(page.locator(".day-crm-title")).to_have_text(["Clients"])
    expect(page.locator(".day-list .crm-action-line")).to_have_text([re.compile("Rappel"), re.compile("Appel")])
    expect(page.locator(".day-list .crm-action-badge.late")).to_have_text("En retard de 1 jour")
    expect(page.locator(".day-list .crm-action-badge.today")).to_have_text("À faire aujourd'hui")
    page.locator(".day-list .crm-action").first.click()
    expect(page.locator("h1")).to_have_text("Clients")


def test_my_day_says_so_when_nothing_is_late_or_due(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    page.click("#day-link")
    expect(page.locator(".day-empty")).to_have_text("Rien en retard, rien à faire aujourd'hui.")


def test_the_action_window_shows_the_history_of_its_status_and_date(wiki):
    from wiki.infrastructure.git_history import GitHistory
    history = GitHistory(wiki.racine)
    page = open_jean(wiki, DEVIS)
    path = f"{ACTIONS}/devis.md"
    history.record("exemple1", "laurent", "Créée")
    wiki.ecrire(path, wiki.fichier(path).replace("statut: TODO", "statut: Progress"))
    history.record("exemple1", "clé chatgpt", "Passée en cours")
    page.reload()

    page.get_by_role("button", name=re.compile("Demande de devis")).click()

    lines = page.locator(".crm-history-line")
    expect(lines).to_have_count(2)
    expect(lines.first).to_contain_text("Statut : TODO → Progress")
    expect(lines.first).to_contain_text("clé chatgpt")
    expect(lines.last).to_contain_text("Créée (TODO · 2026-10-20)")
    expect(lines.last).to_contain_text("laurent")
    save = page.get_by_role("button", name="Enregistrer l'action").bounding_box()
    assert save["y"] < page.locator(".crm-history").bounding_box()["y"]  # les boutons sous le formulaire, l'historique en dessous


def test_the_kanban_is_searched_by_word_person_and_company(wiki):
    open_jean(wiki, ("a", "Devis Élan", "IN", "TODO", "2026-10-20"), ("b", "Appel", "OUT", "TODO", "2026-10-21"))
    wiki.ecrire(f"{ACTIONS}/b.md", wiki.fichier(f"{ACTIONS}/b.md").replace("personne: '[[jean-dupont]]'", "personne: '[[paul-martin]]'"))
    wiki.ecrire("accueil/glossaire-metier/clients/personnes/paul-martin.md", "---\ntitle: Paul Martin\ntype: crm-personne\n---\n")
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")
    titles = page.locator(".crm-board .crm-card-title")
    expect(titles).to_have_text(["Devis Élan", "Appel"])

    page.get_by_label("Rechercher une action").fill("elan")
    expect(titles).to_have_text(["Devis Élan"])
    page.get_by_label("Rechercher une action").fill("")
    page.get_by_label("Filtrer par personne").select_option(label="Paul Martin")
    expect(titles).to_have_text(["Appel"])
    page.get_by_label("Filtrer par personne").select_option(label="Toutes les personnes")
    page.get_by_label("Filtrer par entreprise").select_option(label="NODATA")
    expect(titles).to_have_text(["Devis Élan", "Appel"])
    page.get_by_label("Rechercher une action").fill("zzz")
    expect(titles).to_have_count(0)


# --- Ma semaine ---


def monday_of(day):
    return day - timedelta(days=day.weekday())


def open_week(wiki, *actions):
    open_jean(wiki, *actions)
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")
    page.get_by_role("tab", name="Ma semaine").click()
    return page


def day_column(page, day):
    return page.locator(f'.crm-week-column[data-day="{day.isoformat()}"]')


def test_my_week_has_a_late_column_then_seven_days_with_the_open_actions_of_each(wiki):
    monday = monday_of(DAY)
    before = (monday - timedelta(days=3)).isoformat()
    tuesday = (monday + timedelta(days=1)).isoformat()
    page = open_week(wiki, ("a-vieille", "Relance", "IN", "TODO", before), ("b-mardi", "Appel", "OUT", "Progress", tuesday),
                     ("c-finie", "Envoi", "OUT", "Done", tuesday), ("d-apres", "Plus tard", "IN", "TODO", (monday + timedelta(days=9)).isoformat()))

    expect(page.locator(".crm-week-column")).to_have_count(8)
    expect(page.locator(".crm-week-column .crm-week-title").first).to_have_text("En retard")
    expect(page.locator(".crm-week-column.late .crm-card-title")).to_have_text(["Relance"])
    expect(day_column(page, monday + timedelta(days=1)).locator(".crm-card-title")).to_have_text(["Appel"])
    expect(day_column(page, monday).locator(".crm-week-title")).to_contain_text("lundi")
    expect(day_column(page, monday + timedelta(days=6)).locator(".crm-week-title")).to_contain_text("dimanche")
    expect(page.locator(".crm-week-column.today")).to_have_count(1)
    expect(page.locator(".crm-week-column .crm-card-title")).to_have_text(["Relance", "Appel"])


def test_the_arrows_go_to_the_next_and_previous_week_and_today_comes_back(wiki):
    monday = monday_of(DAY)
    page = open_week(wiki, ("a-suite", "Plus tard", "IN", "TODO", (monday + timedelta(days=8)).isoformat()))
    expect(page.locator(".crm-week-column .crm-card-title")).to_have_count(0)

    page.get_by_role("button", name="Semaine suivante").click()
    expect(day_column(page, monday + timedelta(days=8)).locator(".crm-card-title")).to_have_text(["Plus tard"])
    expect(page.locator(".crm-week-column.today")).to_have_count(0)
    page.get_by_role("button", name="Semaine précédente").click()
    expect(page.locator(".crm-week-column .crm-card-title")).to_have_count(0)
    page.get_by_role("button", name="Semaine suivante").click()
    page.get_by_role("button", name="Aujourd'hui").click()
    expect(page.locator(".crm-week-column.today")).to_have_count(1)


def test_dragging_a_card_to_another_day_changes_its_date(wiki):
    monday = monday_of(DAY)
    page = open_week(wiki, ("a", "Appel", "OUT", "TODO", (monday + timedelta(days=1)).isoformat()))

    page.locator(".crm-week-column .kanban-card").drag_to(day_column(page, monday + timedelta(days=4)).locator(".kanban-cards"))

    saved(wiki, f"{ACTIONS}/a.md", f"date: '{(monday + timedelta(days=4)).isoformat()}'")
    expect(day_column(page, monday + timedelta(days=4)).locator(".crm-card-title")).to_have_text(["Appel"])


def test_an_action_added_from_a_day_has_that_date_and_is_todo(wiki):
    monday = monday_of(DAY)
    page = open_week(wiki)

    day_column(page, monday + timedelta(days=2)).get_by_role("button", name="Ajouter une action").click()
    expect(page.get_by_label("Date")).to_have_value((monday + timedelta(days=2)).isoformat())
    expect(page.get_by_label("Statut")).to_have_value("TODO")


def test_a_long_history_scrolls_inside_the_side_panel(wiki):
    from wiki.infrastructure.git_history import GitHistory
    history = GitHistory(wiki.racine)
    page = open_jean(wiki, DEVIS)
    path = f"{ACTIONS}/devis.md"
    history.record("exemple1", "laurent", "Créée")
    for i in range(8):
        wiki.ecrire(path, wiki.fichier(path).replace(f"date: '2026-10-{20 + i}'", f"date: '2026-10-{21 + i}'"))
        history.record("exemple1", "laurent", f"Reportée {i}")
    page.set_viewport_size({"width": 1200, "height": 500})
    page.reload()

    page.get_by_role("button", name=re.compile("Demande de devis")).click()
    expect(page.locator(".crm-history-line")).to_have_count(9)

    panel = page.locator("dialog.crm-dialog")
    assert panel.evaluate("el => el.scrollHeight > el.clientHeight")  # il y a de quoi défiler
    page.locator(".crm-history-line").last.scroll_into_view_if_needed()
    last = page.locator(".crm-history-line").last.bounding_box()
    assert last["y"] + last["height"] <= 500  # la dernière ligne est atteinte, dans l'écran


def test_the_action_window_says_when_its_history_cannot_be_read(wiki):
    page = open_jean(wiki, DEVIS)
    page.route("**/crm-action-history/**", lambda route: route.abort())

    page.get_by_role("button", name=re.compile("Demande de devis")).click()

    expect(page.locator(".crm-history-error")).to_have_text("Historique indisponible.")
    expect(page.get_by_label("Titre de l'action")).to_have_value("Demande de devis")  # la fenêtre reste utilisable


def test_a_company_sheet_deleted_elsewhere_does_not_raise_a_javascript_error(wiki):
    """Supprimée ailleurs (une IA, Obsidian) : la fiche ouverte se relit, trouve la page absente, et n'en fait pas une erreur."""
    open_jean(wiki)
    with_acme(wiki)
    page = wiki.ouvrir("accueil/glossaire-metier/clients/entreprises/acme", "Acme")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    (wiki.racine / "exemple1/wiki" / ACME).unlink()
    page.wait_for_timeout(2500)  # le temps que le changement arrive à la page, qui relit la fiche

    assert errors == []


def test_cancelling_the_edit_of_the_notes_changes_nothing_and_the_draft_survives_a_redraw(wiki):
    page = open_jean(wiki)
    page.get_by_role("button", name="Modifier les notes").click()
    notes = page.get_by_role("textbox", name="Notes")

    notes.fill("Brouillon jamais enregistré")
    page.get_by_role("button", name="Annuler").click()

    expect(page.get_by_role("textbox", name="Notes")).to_have_count(0)
    expect(page.get_by_text("Pas de notes.")).to_be_visible()
    assert "Brouillon" not in wiki.fichier(JEAN)


def test_a_card_dropped_anywhere_on_a_day_takes_its_date_but_not_on_the_late_column(wiki):
    monday = monday_of(DAY)
    wednesday = monday + timedelta(days=2)
    page = open_week(wiki, ("a", "Appel", "OUT", "TODO", (monday + timedelta(days=1)).isoformat()),
                     ("b", "Retard", "OUT", "TODO", (monday - timedelta(days=3)).isoformat()))

    page.locator(".crm-week-column .kanban-card", has_text="Appel").drag_to(day_column(page, wednesday).locator(".kanban-column-header"))

    saved(wiki, f"{ACTIONS}/a.md", f"date: '{wednesday.isoformat()}'")
    page.locator(".crm-week-column .kanban-card", has_text="Appel").drag_to(page.locator(".crm-week-column.late .kanban-column-header"))
    page.wait_for_timeout(500)
    assert f"date: '{wednesday.isoformat()}'" in wiki.fichier(f"{ACTIONS}/a.md")  # « En retard » ne reçoit rien

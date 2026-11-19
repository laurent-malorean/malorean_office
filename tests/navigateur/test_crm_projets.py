"""CRM, projets : un onglet « Projets » à droite d'« Entreprises » ; on y crée des projets (la couleur est la première libre),
on les renomme, on change leur couleur parmi 10 (plusieurs projets peuvent la partager) et on les supprime ; chacun montre
ses actions en cours et en retard."""

import re
from datetime import date, timedelta

from playwright.sync_api import expect

from tests.fakes import FIXED_DAY

CRM = "accueil/glossaire-metier/clients.md"
PROJECTS = "accueil/glossaire-metier/clients/projets"
JEAN = "accueil/glossaire-metier/clients/personnes/jean-dupont.md"
ACTIONS = "accueil/glossaire-metier/clients/actions"
DAY = date.fromisoformat(FIXED_DAY)  # le jour du navigateur et du serveur de test (conftest)
TODAY = FIXED_DAY


def project_file(title, color):
    return f"---\ntitle: {title}\ntype: crm-projet\ncouleur: {color}\n---\n"


def action_file(title, status, day, project=""):
    link = f"projet: '[[{project}]]'\n" if project else ""
    return (f"---\ntitle: {title}\ntype: crm-action\npersonne: '[[jean-dupont]]'\nsens: OUT\nstatut: {status}\ndate: '{day}'\n"
            f"canal:\nauteur: marie\nentreprise: NODATA\n{link}---\n")


def open_crm(wiki, projects=(), actions=(), tab="Projets"):
    """Le CRM « Clients » avec ses projets (nom de page, titre, couleur) et des actions (nom, titre, statut, date, projet)."""
    wiki.ecrire(CRM, "---\ntitle: Clients\ntype: crm\n---\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Clients](glossaire-metier/clients.md)\n")
    if projects:
        wiki.ecrire(f"{PROJECTS}.md", "---\ntitle: Projets\ntype: crm-dossier\n---\n")
    for name, title, color in projects:
        wiki.ecrire(f"{PROJECTS}/{name}.md", project_file(title, color))
    if actions:
        wiki.ecrire("accueil/glossaire-metier/clients/personnes.md", "---\ntitle: Personnes\ntype: crm-dossier\n---\n")
        wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\n---\n")
        wiki.ecrire(f"{ACTIONS}.md", "---\ntitle: Actions\ntype: crm-dossier\n---\n")
    for name, *fields in actions:
        wiki.ecrire(f"{ACTIONS}/{name}.md", action_file(*fields))
    page = wiki.ouvrir("accueil/glossaire-metier/clients", "Clients")
    if tab != "Kanban":
        page.get_by_role("tab", name=tab).click()
    return page


def saved(wiki, path, wanted, present=True):
    for _ in range(50):
        try:
            if (wanted in wiki.fichier(path)) == present:
                return
        except FileNotFoundError:
            if not present:
                return
        wiki.page.wait_for_timeout(100)
    assert (wanted in wiki.fichier(path)) == present


def row(page, title):
    """La ligne d'un projet : celle dont le champ de nom porte son titre."""
    return page.locator(".crm-project-row", has=page.get_by_label(f"Renommer {title}"))


SITE = ("refonte-du-site", "Refonte du site", "rouge")
MOBILE = ("site-mobile", "Site mobile", "orange")


def test_the_projects_tab_comes_after_companies_and_starts_empty(wiki):
    page = open_crm(wiki)

    expect(page.get_by_role("tab")).to_have_text(["Kanban", "Ma semaine", "Personnes", "Entreprises", "Projets"])
    expect(page.locator(".crm-projects")).to_contain_text("Aucun projet pour l'instant.")


def test_a_project_is_created_with_the_least_used_color(wiki):
    page = open_crm(wiki)

    for title in ("Refonte du site", "Site mobile"):
        page.get_by_role("button", name="Nouveau projet").click()
        page.get_by_label("Nom du nouveau projet").fill(title)
        page.get_by_label("Nom du nouveau projet").press("Enter")
        expect(row(page, title)).to_be_visible()

    saved(wiki, f"{PROJECTS}/refonte-du-site.md", "couleur: rouge")
    saved(wiki, f"{PROJECTS}/site-mobile.md", "couleur: orange")
    expect(page.locator(".crm-project-name")).to_have_count(2)


def test_a_project_is_renamed_in_its_row(wiki):
    page = open_crm(wiki, [SITE])

    name = page.get_by_label("Renommer Refonte du site")
    name.fill("Refonte 2027")
    name.press("Enter")

    saved(wiki, f"{PROJECTS}/refonte-du-site.md", "title: Refonte 2027")
    expect(page.get_by_label("Renommer Refonte 2027")).to_be_visible()


def test_the_color_is_changed_from_a_palette_where_every_color_can_be_chosen(wiki):
    page = open_crm(wiki, [SITE, MOBILE])

    page.get_by_role("button", name="Couleur de Refonte du site : rouge").click()
    palette = page.locator(".crm-palette")
    expect(palette.get_by_role("button")).to_have_count(10)
    expect(palette.get_by_role("button", name="orange")).to_be_enabled()  # même prise par « Site mobile »
    expect(palette.get_by_role("button", name="rouge")).to_have_attribute("aria-pressed", "true")  # la sienne
    palette.get_by_role("button", name="bleu").click()

    saved(wiki, f"{PROJECTS}/refonte-du-site.md", "couleur: bleu")
    expect(page.get_by_role("button", name="Couleur de Refonte du site : bleu")).to_be_visible()
    expect(page.locator(".crm-palette")).to_have_count(0)  # la palette se referme


def test_a_project_shows_its_open_and_late_actions(wiki):
    three_days_ago = (DAY - timedelta(days=3)).isoformat()
    page = open_crm(wiki, [SITE, MOBILE], [
        ("retard", "Relancer Acme", "TODO", three_days_ago, "refonte-du-site"),
        ("aujourdhui", "Envoyer le devis", "Progress", TODAY, "refonte-du-site"),
        ("fait", "Appel passé", "Done", three_days_ago, "refonte-du-site"),
    ])

    site = row(page, "Refonte du site")
    expect(site.locator(".crm-project-open")).to_have_text("2 en cours")
    expect(site.locator(".crm-project-late")).to_have_text("1 en retard")
    mobile = row(page, "Site mobile")
    expect(mobile.locator(".crm-project-open")).to_have_text("0 en cours")
    expect(mobile.locator(".crm-project-late")).to_have_count(0)


def test_deleting_a_project_asks_first_and_frees_its_actions(wiki):
    page = open_crm(wiki, [SITE, MOBILE], [("devis", "Relancer Acme", "TODO", TODAY, "refonte-du-site")])

    page.get_by_role("button", name="Supprimer Refonte du site").click()
    dialog = page.locator("dialog.confirm")
    expect(dialog).to_contain_text("Refonte du site")
    expect(dialog).to_contain_text("Sans projet")
    dialog.get_by_role("button", name="Annuler").click()
    expect(row(page, "Refonte du site")).to_be_visible()  # rien n'a été supprimé

    page.get_by_role("button", name="Supprimer Refonte du site").click()
    page.locator("dialog.confirm").get_by_role("button", name="Supprimer").click()

    expect(row(page, "Refonte du site")).to_have_count(0)
    saved(wiki, f"{ACTIONS}/devis.md", "projet:", present=False)
    assert "Relancer Acme" in wiki.fichier(f"{ACTIONS}/devis.md")  # l'action n'est pas supprimée
    expect(row(page, "Site mobile")).to_be_visible()


# --- Le projet d'une action : sur sa carte, et dans une liste déroulante de sa fenêtre ---


def card(page, status, title):
    column = page.locator(".crm-board .kanban-column").filter(has=page.locator(".kanban-column-title", has_text=status))
    return column.locator(".crm-card", has_text=title)


def test_a_card_shows_the_project_of_its_action_in_its_color(wiki):
    page = open_crm(wiki, [SITE, MOBILE], [
        ("a", "Relancer Acme", "TODO", TODAY, "refonte-du-site"),
        ("b", "Appeler Globex", "TODO", TODAY, ""),
    ], tab="Kanban")

    tag = card(page, "TODO", "Relancer Acme").locator(".crm-card-project")
    expect(tag).to_have_text("Refonte du site")
    expect(tag.locator(".crm-project-dot")).to_have_css("background-color", "rgb(220, 38, 38)")  # rouge
    expect(card(page, "TODO", "Appeler Globex").locator(".crm-card-project")).to_have_count(0)


def test_the_project_of_an_action_is_changed_from_a_dropdown_in_its_window(wiki):
    page = open_crm(wiki, [SITE, MOBILE], [("a", "Relancer Acme", "TODO", TODAY, "refonte-du-site")], tab="Kanban")

    card(page, "TODO", "Relancer Acme").click()
    project = page.get_by_label("Projet", exact=True)
    expect(project.locator("option")).to_have_text(["Sans projet", "Refonte du site", "Site mobile"])
    expect(project).to_have_value("accueil/glossaire-metier/clients/projets/refonte-du-site")
    project.select_option(label="Site mobile")

    saved(wiki, f"{ACTIONS}/a.md", "projet: '[[site-mobile]]'")
    expect(card(page, "TODO", "Relancer Acme").locator(".crm-card-project")).to_have_text("Site mobile")

    page.keyboard.press("Escape")  # la fenêtre reste ouverte après un enregistrement : on la ferme
    card(page, "TODO", "Relancer Acme").click()
    page.get_by_label("Projet", exact=True).select_option(label="Sans projet")

    saved(wiki, f"{ACTIONS}/a.md", "projet:", present=False)
    expect(card(page, "TODO", "Relancer Acme").locator(".crm-card-project")).to_have_count(0)


def test_a_new_action_from_the_kanban_can_be_given_a_project(wiki):
    page = open_crm(wiki, [SITE], [("a", "Relancer Acme", "TODO", TODAY, "")], tab="Kanban")

    page.locator(".crm-board .kanban-column").first.get_by_role("button", name="Ajouter une action").click()
    page.get_by_role("button", name="Plus de détails").click()
    page.get_by_label("Personne", exact=True).select_option(label="Jean Dupont · NODATA")
    page.get_by_label("Titre de l'action").fill("Préparer la démo")
    page.get_by_label("Projet", exact=True).select_option(label="Refonte du site")
    page.get_by_role("button", name="Enregistrer l'action").click()

    saved_text = None
    for _ in range(50):
        found = [f for f in (wiki.racine / "exemple1" / "wiki" / ACTIONS).glob("*preparer-la-demo*.md")]
        if found:
            saved_text = found[0].read_text(encoding="utf-8")
            if "projet:" in saved_text:
                break
        page.wait_for_timeout(100)
    assert saved_text and "projet: '[[refonte-du-site]]'" in saved_text


def test_dragging_a_card_to_another_column_keeps_its_project(wiki):
    page = open_crm(wiki, [SITE], [("a", "Relancer Acme", "TODO", TODAY, "refonte-du-site")], tab="Kanban")

    card(page, "TODO", "Relancer Acme").drag_to(page.locator(".crm-board .kanban-column").nth(2).locator(".kanban-cards"))

    saved(wiki, f"{ACTIONS}/a.md", "statut: WaitingFor")
    assert "projet: '[[refonte-du-site]]'" in wiki.fichier(f"{ACTIONS}/a.md")


def test_the_window_opened_from_a_person_sheet_also_has_the_project_dropdown(wiki):
    open_crm(wiki, [SITE], [("a", "Relancer Acme", "TODO", TODAY, "")], tab="Kanban")
    page = wiki.ouvrir("accueil/glossaire-metier/clients/personnes/jean-dupont", "Jean Dupont")

    page.locator(".crm-action", has_text="Relancer Acme").click()

    expect(page.get_by_label("Projet", exact=True).locator("option")).to_have_text(["Sans projet", "Refonte du site"])


# --- Le filtre du Kanban par projets ---

THREE = [
    ("a", "Relancer Acme", "TODO", TODAY, "refonte-du-site"),
    ("b", "Appeler Globex", "TODO", TODAY, "site-mobile"),
    ("c", "Rappeler Marie", "TODO", TODAY, ""),
    ("d", "Envoyer le devis", "Progress", TODAY, "refonte-du-site"),
]


def titles_on_board(page):
    return page.locator(".crm-board .crm-card-title")


def test_the_filter_row_has_all_projects_first_then_one_button_per_project(wiki):
    page = open_crm(wiki, [SITE, MOBILE], THREE, tab="Kanban")

    row = page.locator(".crm-project-filter")
    expect(row.get_by_role("button")).to_have_text(["Tous les projets", "Refonte du site", "Site mobile"])
    expect(row.get_by_role("button", name="Tous les projets")).to_have_attribute("aria-pressed", "true")
    expect(row.get_by_role("button", name="Refonte du site")).to_have_attribute("aria-pressed", "false")


def test_without_any_project_there_is_no_filter_row(wiki):
    page = open_crm(wiki, [], [("c", "Rappeler Marie", "TODO", TODAY, "")], tab="Kanban")

    expect(page.locator(".crm-board")).to_be_visible()
    expect(page.locator(".crm-project-filter")).to_have_count(0)


def test_clicking_projects_keeps_only_their_cards_and_they_add_up(wiki):
    page = open_crm(wiki, [SITE, MOBILE], THREE, tab="Kanban")
    row = page.locator(".crm-project-filter")
    expect(titles_on_board(page)).to_have_count(4)

    row.get_by_role("button", name="Refonte du site").click()
    expect(titles_on_board(page)).to_have_text(["Relancer Acme", "Envoyer le devis"])
    expect(row.get_by_role("button", name="Refonte du site")).to_have_attribute("aria-pressed", "true")
    expect(row.get_by_role("button", name="Tous les projets")).to_have_attribute("aria-pressed", "false")

    row.get_by_role("button", name="Site mobile").click()
    expect(titles_on_board(page)).to_have_count(3)  # le cumul ; l'action « sans projet » est masquée
    assert sorted(titles_on_board(page).all_inner_texts()) == ["Appeler Globex", "Envoyer le devis", "Relancer Acme"]

    row.get_by_role("button", name="Refonte du site").click()  # on décoche
    expect(titles_on_board(page)).to_have_text(["Appeler Globex"])

    row.get_by_role("button", name="Tous les projets").click()
    expect(titles_on_board(page)).to_have_count(4)
    expect(row.get_by_role("button", name="Tous les projets")).to_have_attribute("aria-pressed", "true")
    expect(row.get_by_role("button", name="Site mobile")).to_have_attribute("aria-pressed", "false")


def test_the_filter_changes_the_cards_of_the_columns_but_not_the_total_of_the_banner(wiki):
    page = open_crm(wiki, [SITE, MOBILE], THREE, tab="Kanban")

    page.locator(".crm-project-filter").get_by_role("button", name="Site mobile").click()

    todo = page.locator(".crm-board .kanban-column").first
    expect(todo.locator(".kanban-count")).to_have_text("1")
    expect(page.locator(".crm-open-count")).to_have_text(["3 actions à faire", "1 action en cours"])


def test_a_new_action_takes_the_filtered_project_only_when_there_is_exactly_one(wiki):
    page = open_crm(wiki, [SITE, MOBILE], THREE, tab="Kanban")
    row = page.locator(".crm-project-filter")
    todo = page.locator(".crm-board .kanban-column").first

    row.get_by_role("button", name="Site mobile").click()
    todo.get_by_role("button", name="Ajouter une action").click()
    page.get_by_role("button", name="Plus de détails").click()
    expect(page.get_by_label("Projet", exact=True)).to_have_value("accueil/glossaire-metier/clients/projets/site-mobile")
    page.get_by_role("button", name="Fermer").click()

    row.get_by_role("button", name="Refonte du site").click()  # deux projets : aucun n'est repris
    todo.get_by_role("button", name="Ajouter une action").click()
    page.get_by_role("button", name="Plus de détails").click()
    expect(page.get_by_label("Projet", exact=True)).to_have_value("")


def test_the_projects_tab_opens_the_kanban_filtered_on_a_project(wiki):
    page = open_crm(wiki, [SITE, MOBILE], THREE)

    page.get_by_role("button", name="Voir les actions de Site mobile").click()

    expect(page.get_by_role("tab", name="Kanban")).to_have_attribute("aria-selected", "true")
    expect(titles_on_board(page)).to_have_text(["Appeler Globex"])
    expect(page.locator(".crm-project-filter").get_by_role("button", name="Site mobile")).to_have_attribute("aria-pressed", "true")


def test_a_project_unfolds_on_its_open_actions_most_late_first(wiki):
    three_days_ago = (DAY - timedelta(days=3)).isoformat()
    page = open_crm(wiki, [SITE], [
        ("jour", "Envoyer le devis", "Progress", TODAY, "refonte-du-site"),
        ("retard", "Relancer Acme", "TODO", three_days_ago, "refonte-du-site"),
        ("fait", "Appel passé", "Done", three_days_ago, "refonte-du-site"),
    ])
    expect(page.locator(".crm-projects .crm-action-line")).to_have_count(0)

    page.get_by_role("button", name="Déplier Refonte du site").click()

    lines = page.locator(".crm-projects .crm-action-line")
    expect(lines).to_have_text([re.compile("Relancer Acme"), re.compile("Envoyer le devis")])
    expect(lines.first).to_have_text(f"{three_days_ago} · OUT · TODO · Jean Dupont · NODATA · Relancer Acme")
    expect(page.locator(".crm-projects .crm-action-badge.late")).to_have_text("En retard de 3 jours")
    page.locator(".crm-projects .crm-action").first.click()
    expect(page.get_by_label("Titre de l'action")).to_have_value("Relancer Acme")


# --- Lisibilité dans les deux thèmes (clair, sombre) : le texte sur chaque pastille de projet et de retard, contraste 4,5 au moins ---

COLORS = ("rouge", "orange", "jaune", "vert", "turquoise", "bleu", "violet", "rose", "marron", "ardoise")

RGB_OF = """(el, property) => {
  const pixel = document.createElement("canvas").getContext("2d");
  pixel.fillStyle = getComputedStyle(el)[property]; pixel.fillRect(0, 0, 1, 1);
  return Array.from(pixel.getImageData(0, 0, 1, 1).data).slice(0, 3);
}"""


def luminance(rgb):
    linear = [c / 255 / 12.92 if c / 255 <= 0.03928 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def worst_contrast(element):
    return contrast(element.evaluate(RGB_OF, "color"), element.evaluate(RGB_OF, "backgroundColor"))


def test_project_and_late_pills_are_readable_in_light_and_dark(wiki):
    yesterday = (DAY - timedelta(days=1)).isoformat()
    projects = [(f"p-{color}", f"Projet {color}", color) for color in COLORS]
    actions = [(f"a-{color}", f"Action {color}", "TODO", yesterday, f"p-{color}") for color in COLORS]
    actions.append(("a-jour", "Action du jour", "TODO", TODAY, "p-rouge"))
    page = open_crm(wiki, projects, actions, tab="Kanban")
    expect(page.locator(".crm-board .crm-card-project")).to_have_count(11)
    for scheme in ("light", "dark"):
        page.emulate_media(color_scheme=scheme)
        assert (luminance(page.locator("body").evaluate(RGB_OF, "backgroundColor")) < 0.1) == (scheme == "dark")
        elements = [("pastille d'un projet", e) for e in page.locator(".crm-filter-pill").all()]
        elements += [("étiquette d'une carte", e) for e in page.locator(".crm-board .crm-card-project").all()]
        elements += [("retard", e) for e in page.locator(".crm-board .crm-card-badge.late").all()[:1]]
        elements += [("à faire aujourd'hui", e) for e in page.locator(".crm-board .crm-card-badge.today").all()]
        assert len(elements) == 11 + 11 + 1 + 1  # « Tous les projets » et 10 projets ; 11 étiquettes ; les deux pastilles
        for pill in page.locator(".crm-filter-pill").all()[1:]:  # chaque projet coché : le bouton plein, au texte de sa couleur
            pill.click()
            elements.append(("bouton plein", pill))
            assert worst_contrast(pill) >= 4.5, (scheme, "bouton plein", pill.inner_text())
            pill.click()
        for name, element in elements:
            assert worst_contrast(element) >= 4.5, (scheme, name, element.inner_text())


# --- Contexte d'une action : ce que l'écran ne dit pas déjà, avant son titre ---


def test_people_and_companies_tabs_show_the_project_of_each_action(wiki):
    page = open_crm(wiki, [SITE], [
        ("devis", "Envoyer le devis", "Progress", TODAY, "refonte-du-site"),
        ("appel", "Appeler", "TODO", TODAY),
    ], tab="Entreprises")

    page.get_by_role("button", name="Déplier NODATA").click()
    page.get_by_role("button", name="Déplier Jean Dupont").click()
    devis = page.locator(".crm-action-line", has_text="Envoyer le devis")
    expect(devis).to_have_text(f"{TODAY} · OUT · Progress · Refonte du site · Envoyer le devis")
    expect(devis.locator(".crm-card-project")).to_have_text("Refonte du site")
    expect(page.locator(".crm-action-line", has_text="Appeler")).to_have_text(f"{TODAY} · OUT · TODO · Appeler")

    page.get_by_role("tab", name="Personnes").click()
    expect(page.locator(".crm-action-line", has_text="Envoyer le devis")).to_have_text(f"{TODAY} · OUT · Progress · Refonte du site · Envoyer le devis")


def test_the_page_of_a_status_shows_the_person_and_the_project_of_each_action(wiki):
    days = [(DAY - timedelta(days=i)).isoformat() for i in range(11)]
    page = open_crm(wiki, [SITE], [(f"fait-{i}", f"Fait {i}", "Done", day, "refonte-du-site") for i, day in enumerate(days)], tab="Kanban")

    page.get_by_role("button", name="Voir tout (11)").click()
    expect(page.locator(".crm-status-page .crm-action-line").first).to_have_text(f"{TODAY} · OUT · Done · Jean Dupont · NODATA · Refonte du site · Fait 0")

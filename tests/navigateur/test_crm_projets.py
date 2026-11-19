"""CRM, projets : un onglet « Projets » à droite d'« Entreprises » ; on y crée des projets (la couleur est la première libre),
on les renomme, on change leur couleur parmi 20 (jamais deux fois la même dans un CRM) et on les supprime ; chacun montre
ses actions en cours et en retard."""

from datetime import date, timedelta

from playwright.sync_api import expect

CRM = "accueil/glossaire-metier/clients.md"
PROJECTS = "accueil/glossaire-metier/clients/projets"
JEAN = "accueil/glossaire-metier/clients/personnes/jean-dupont.md"
ACTIONS = "accueil/glossaire-metier/clients/actions"
TODAY = date.today().isoformat()


def project_file(title, color):
    return f"---\ntitle: {title}\ntype: crm-projet\ncouleur: {color}\n---\n"


def action_file(title, status, day, project=""):
    link = f"projet: '[[{project}]]'\n" if project else ""
    return (f"---\ntitle: {title}\ntype: crm-action\npersonne: '[[jean-dupont]]'\nsens: OUT\nstatut: {status}\ndate: '{day}'\n"
            f"canal:\nauteur: marie\nentreprise: NODATA\n{link}---\n")


def open_crm(wiki, projects=(), actions=()):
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
    page.get_by_role("tab", name="Projets").click()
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
MOBILE = ("site-mobile", "Site mobile", "corail")


def test_the_projects_tab_comes_after_companies_and_starts_empty(wiki):
    page = open_crm(wiki)

    expect(page.get_by_role("tab")).to_have_text(["Kanban", "Personnes", "Entreprises", "Projets"])
    expect(page.locator(".crm-projects")).to_contain_text("Aucun projet pour l'instant.")


def test_a_project_is_created_with_the_first_free_color(wiki):
    page = open_crm(wiki)

    for title in ("Refonte du site", "Site mobile"):
        page.get_by_role("button", name="Nouveau projet").click()
        page.get_by_label("Nom du nouveau projet").fill(title)
        page.get_by_label("Nom du nouveau projet").press("Enter")
        expect(row(page, title)).to_be_visible()

    saved(wiki, f"{PROJECTS}/refonte-du-site.md", "couleur: rouge")
    saved(wiki, f"{PROJECTS}/site-mobile.md", "couleur: corail")
    expect(page.locator(".crm-project-name")).to_have_count(2)


def test_a_project_is_renamed_in_its_row(wiki):
    page = open_crm(wiki, [SITE])

    name = page.get_by_label("Renommer Refonte du site")
    name.fill("Refonte 2027")
    name.press("Enter")

    saved(wiki, f"{PROJECTS}/refonte-du-site.md", "title: Refonte 2027")
    expect(page.get_by_label("Renommer Refonte 2027")).to_be_visible()


def test_the_color_is_changed_from_a_palette_where_taken_colors_are_greyed(wiki):
    page = open_crm(wiki, [SITE, MOBILE])

    page.get_by_role("button", name="Couleur de Refonte du site : rouge").click()
    palette = page.locator(".crm-palette")
    expect(palette.get_by_role("button")).to_have_count(20)
    expect(palette.get_by_role("button", name="corail")).to_be_disabled()  # prise par « Site mobile »
    expect(palette.get_by_role("button", name="rouge")).to_have_attribute("aria-pressed", "true")  # la sienne
    palette.get_by_role("button", name="bleu").click()

    saved(wiki, f"{PROJECTS}/refonte-du-site.md", "couleur: bleu")
    expect(page.get_by_role("button", name="Couleur de Refonte du site : bleu")).to_be_visible()
    expect(page.locator(".crm-palette")).to_have_count(0)  # la palette se referme


def test_a_project_shows_its_open_and_late_actions(wiki):
    three_days_ago = (date.today() - timedelta(days=3)).isoformat()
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

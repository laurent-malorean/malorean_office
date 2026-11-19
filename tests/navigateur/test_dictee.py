"""Dictée vocale : un bouton micro sur les champs de texte (description d'une action CRM, description d'une carte
Kanban, Markdown d'une page…). Le texte s'insère à la position du curseur. Le micro n'existe pas ici : une fausse
reconnaissance vocale, que le test pilote, remplace celle du navigateur."""

from playwright.sync_api import expect

CRM = "accueil/glossaire-metier/clients.md"
JEAN = "accueil/glossaire-metier/clients/personnes/jean-dupont.md"
ACTIONS = "accueil/glossaire-metier/clients/actions"
BOARD = "accueil/glossaire-metier/projet.md"

FAUSSE_VOIX = """
window.__voix = {
  sessions: [],
  dire(texte, definitif = true) {
    this.sessions.at(-1).onresult({ resultIndex: 0, results: [Object.assign([{ transcript: texte }], { isFinal: definitif })] });
  },
  refuser(code) {
    const session = this.sessions.at(-1);
    session.onerror({ error: code });
    session.onend();
  },
};
window.SpeechRecognition = class {
  constructor() { window.__voix.sessions.push(this); }
  start() {}
  stop() { this.onend(); }
};
"""
SANS_VOIX = "delete window.SpeechRecognition; delete window.webkitSpeechRecognition;"


def dire(page, texte, definitif=True):
    page.evaluate("([texte, definitif]) => window.__voix.dire(texte, definitif)", [texte, definitif])


def open_jean(wiki):
    wiki.ecrire(CRM, "---\ntitle: Clients\ntype: crm\n---\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Clients](glossaire-metier/clients.md)\n")
    wiki.ecrire("accueil/glossaire-metier/clients/personnes.md", "---\ntitle: Personnes\ntype: crm-dossier\n---\n")
    wiki.ecrire(JEAN, "---\ntitle: Jean Dupont\ntype: crm-personne\n---\n")
    return wiki.ouvrir("accueil/glossaire-metier/clients/personnes/jean-dupont", "Jean Dupont")


def saved(wiki, path, wanted):
    for _ in range(50):
        if wanted in wiki.fichier(path):
            return
        wiki.page.wait_for_timeout(100)
    assert wanted in wiki.fichier(path)


def saved_in(wiki, folder, wanted):
    """Attend qu'un fichier du dossier contienne ce texte (l'enregistrement suit le geste, sous un nom qu'on ne choisit pas)."""
    for _ in range(50):
        directory = wiki.racine / "exemple1" / "wiki" / folder
        if directory.is_dir() and any(wanted in f.read_text(encoding="utf-8") for f in directory.glob("*.md")):
            return
        wiki.page.wait_for_timeout(100)
    raise AssertionError(f"« {wanted} » n'est enregistré dans aucun fichier de {folder}")


def test_the_description_of_an_action_is_dictated_live_then_saved(wiki):
    wiki.page.add_init_script(FAUSSE_VOIX)
    page = open_jean(wiki)
    page.get_by_role("button", name="Nouvelle action OUT").click()
    description = page.get_by_label("Description")

    page.get_by_role("button", name="Dicter").click()
    dire(page, "appelé ce matin", definitif=False)
    expect(page.locator(".dictation-interim")).to_have_text("appelé ce matin")
    expect(description).to_have_value("")  # le provisoire n'est pas dans le champ

    dire(page, "appelé ce matin")
    expect(description).to_have_value("Appelé ce matin")
    expect(page.locator(".dictation-interim")).to_have_text("")
    dire(page, "il rappellera demain")
    expect(description).to_have_value("Appelé ce matin il rappellera demain")

    page.get_by_role("button", name="Arrêter la dictée").click()
    expect(page.get_by_role("button", name="Dicter")).to_be_visible()
    page.get_by_label("Titre de l'action").fill("Appel")
    page.get_by_role("button", name="Enregistrer l'action").click()
    saved_in(wiki, ACTIONS, "Appelé ce matin il rappellera demain")


def test_the_dictated_text_goes_where_the_caret_is_and_replaces_the_selection(wiki):
    wiki.page.add_init_script(FAUSSE_VOIX)
    page = open_jean(wiki)
    page.get_by_role("button", name="Nouvelle action OUT").click()
    description = page.get_by_label("Description")
    description.fill("début fin")
    description.evaluate("(t) => t.setSelectionRange(5, 5)")

    page.get_by_role("button", name="Dicter").click()  # le bouton ne prend pas le focus : le curseur reste où il était
    dire(page, "milieu")
    expect(description).to_have_value("début milieu fin")

    description.evaluate("(t) => t.setSelectionRange(6, 12)")
    dire(page, "centre")
    expect(description).to_have_value("début centre fin")


def test_the_description_of_a_kanban_card_is_dictated(wiki):
    wiki.page.add_init_script(FAUSSE_VOIX)
    wiki.ecrire(BOARD, "---\ntitle: Projet\ntype: kanban\n---\n## À faire\n\n### Préparer la démo\n")
    wiki.ecrire("accueil/glossaire-metier.md", wiki.fichier("accueil/glossaire-metier.md") + "\n[Projet](glossaire-metier/projet.md)\n")
    page = wiki.ouvrir("accueil/glossaire-metier/projet", "Projet")
    page.locator(".kanban-card", has_text="Préparer la démo").click()
    dialog = page.locator("dialog.kanban-dialog[open]")

    dialog.get_by_role("button", name="Modifier la description").click()
    dialog.locator(".kanban-section", has=page.locator(".kanban-description-input")).get_by_role("button", name="Dicter").click()
    dire(page, "prévoir les slides")
    expect(dialog.locator(".kanban-description-input")).to_have_value("Prévoir les slides")
    dialog.get_by_role("button", name="Enregistrer la description").click()
    saved(wiki, BOARD, "Prévoir les slides")


def test_a_refused_dictation_says_what_to_do_and_the_button_comes_back(wiki):
    wiki.page.add_init_script(FAUSSE_VOIX)
    page = open_jean(wiki)
    page.get_by_role("button", name="Nouvelle action OUT").click()

    page.get_by_role("button", name="Dicter").click()
    page.evaluate("() => window.__voix.refuser('service-not-allowed')")

    expect(page.locator(".toast.error")).to_contain_text("écran d'accueil")
    expect(page.get_by_role("button", name="Dicter")).to_be_visible()


def test_without_speech_recognition_in_the_browser_there_is_no_microphone_button(wiki):
    wiki.page.add_init_script(SANS_VOIX)
    page = open_jean(wiki)
    page.get_by_role("button", name="Nouvelle action OUT").click()

    expect(page.get_by_label("Description")).to_be_visible()
    expect(page.get_by_role("button", name="Dicter")).to_have_count(0)

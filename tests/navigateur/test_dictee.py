"""Dictée vocale : un bouton micro sur les champs de texte (description d'une action CRM, description d'une carte
Kanban, Markdown d'une page…). Le texte s'insère à la position du curseur. Le micro n'existe pas ici : une fausse
reconnaissance vocale, que le test pilote, remplace celle du navigateur."""

import re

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
  ouvrirMicro() { this.sessions.at(-1).onaudiostart(); },
  entendre() { this.sessions.at(-1).onspeechstart(); },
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
    saved(wiki, BOARD.replace(".md", "/preparer-la-demo.md"), "Prévoir les slides")  # la page de la carte


def test_the_state_of_the_dictation_is_shown_under_the_field(wiki):
    """Un message en bas de l'écran peut être caché par le clavier d'un téléphone : l'état est sous le champ."""
    wiki.page.add_init_script(FAUSSE_VOIX)
    page = open_jean(wiki)
    page.get_by_role("button", name="Nouvelle action OUT").click()
    status = page.locator(".dictation-status")

    page.get_by_role("button", name="Dicter").click()
    expect(status).to_have_text("Démarrage de la dictée…")
    page.evaluate("() => window.__voix.ouvrirMicro()")
    expect(status).to_have_text("Micro ouvert : parlez.")
    page.evaluate("() => window.__voix.entendre()")
    expect(status).to_have_text("Je vous entends…")

    page.get_by_role("button", name="Arrêter la dictée").click()
    expect(status).to_have_text("")


def test_a_microphone_that_never_opens_says_what_to_check(wiki):
    wiki.page.clock.install()
    wiki.page.add_init_script(FAUSSE_VOIX)
    page = open_jean(wiki)
    page.get_by_role("button", name="Nouvelle action OUT").click()

    page.get_by_role("button", name="Dicter").click()
    page.clock.fast_forward(7000)

    expect(page.locator(".dictation-status")).to_contain_text("Le micro ne s'est pas ouvert")
    expect(page.locator(".dictation-status")).to_contain_text("Clavier")


def test_a_refused_dictation_stays_written_under_the_field(wiki):
    wiki.page.add_init_script(FAUSSE_VOIX)
    page = open_jean(wiki)
    page.get_by_role("button", name="Nouvelle action OUT").click()

    page.get_by_role("button", name="Dicter").click()
    page.evaluate("() => window.__voix.refuser('service-not-allowed')")

    expect(page.locator(".dictation-status")).to_contain_text("écran d'accueil")
    expect(page.locator(".dictation-status")).to_have_class(re.compile(r"\berror\b"))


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


def test_a_page_block_is_dictated_and_kept_when_the_dictation_stops(wiki):
    wiki.page.add_init_script(FAUSSE_VOIX)
    page = wiki.ouvrir("accueil/listes", "Listes")
    wiki.bloc(0).click()
    textarea = page.locator(".block-textarea")
    textarea.press("End")

    page.get_by_role("button", name="Dicter").click()
    dire(page, "ajouté à la voix")
    expect(textarea).to_have_value(re.compile(r"Ajouté à la voix$"))
    page.get_by_role("button", name="Arrêter la dictée").click()
    expect(page.locator(".block-editing")).to_have_count(1)  # arrêter la dictée ne ferme pas le bloc

    textarea.press("Enter")  # enregistre le bloc et ouvre le suivant
    page.keyboard.press("Escape")
    expect(page.locator(".block-editing")).to_have_count(0)
    saved(wiki, "accueil/listes.md", "Ajouté à la voix")


def test_pressing_the_microphone_does_not_close_the_block_when_the_press_takes_the_focus_away(wiki):
    """Sur un écran tactile, appuyer sur le bouton peut sortir le focus du champ : un bloc qui perd le focus s'enregistre
    et se ferme, mais pas ici."""
    wiki.page.add_init_script(FAUSSE_VOIX)
    page = wiki.ouvrir("accueil/listes", "Listes")
    wiki.bloc(0).click()
    textarea = page.locator(".block-textarea")
    textarea.press("End")
    micro = page.get_by_role("button", name="Dicter")

    micro.dispatch_event("pointerdown")
    textarea.evaluate("(t) => t.blur()")
    page.wait_for_timeout(200)
    expect(page.locator(".block-editing")).to_have_count(1)  # toujours en saisie, rien n'est enregistré

    micro.dispatch_event("pointerup")
    expect(textarea).to_be_focused()  # le focus revient au champ
    micro.click()
    dire(page, "suite")
    expect(textarea).to_have_value(re.compile(r"Suite$"))

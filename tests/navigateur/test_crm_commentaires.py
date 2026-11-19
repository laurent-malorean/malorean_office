"""CRM : les commentaires d'une action, comme ceux d'une carte de Kanban : signés et datés par le wiki, du plus récent
au plus ancien, modifiés et supprimés par leur auteur ; la carte de l'action en montre le nombre."""

import re

from playwright.sync_api import expect

from tests.navigateur.conftest import LOGIN
from tests.navigateur.test_crm_ecran import ACTIONS, DEVIS, open_board, saved

FILE = f"{ACTIONS}/{DEVIS[0]}.md"


def open_action(wiki):
    page = open_board(wiki)
    page.locator(".kanban-card").first.click()
    return page, page.locator("dialog.crm-dialog")


def comment(panel, text):
    panel.get_by_label("Écrire un commentaire").fill(text)
    panel.get_by_role("button", name="Commenter").click()


def test_a_comment_is_signed_dated_and_shown_on_the_card(wiki):
    page, panel = open_action(wiki)

    comment(panel, "Relancé par téléphone")
    expect(panel.locator(".kanban-comment-text")).to_have_text(["Relancé par téléphone"])
    panel.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, FILE, f"#### Commentaires\n- **{LOGIN}** · ")
    assert re.search(rf"- \*\*{LOGIN}\*\* · \d{{4}}-\d\d-\d\d \d\d:\d\d · Relancé par téléphone", wiki.fichier(FILE))
    expect(page.locator(".kanban-card").first.locator(".kanban-badge-comments")).to_have_text("1")

    page.locator(".kanban-card").first.click()  # rouverte : signé par le wiki
    expect(panel.locator(".kanban-comment-author")).to_have_text([LOGIN])
    expect(panel.locator(".kanban-comment-date")).to_have_text([re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d")])


def test_the_author_edits_and_deletes_their_comments_and_the_newest_comes_first(wiki):
    page, panel = open_action(wiki)
    comment(panel, "Premier")
    comment(panel, "Second")
    expect(panel.locator(".kanban-comment-text")).to_have_text(["Second", "Premier"])

    panel.get_by_role("button", name="Modifier le commentaire").first.click()
    panel.get_by_label("Commentaire", exact=True).fill("Second, corrigé")
    panel.get_by_role("button", name="Enregistrer le commentaire").click()
    panel.get_by_role("button", name="Supprimer le commentaire").last.click()
    expect(panel.locator(".kanban-comment-text")).to_have_text(["Second, corrigé"])
    panel.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, FILE, "Second, corrigé")
    assert "Premier" not in wiki.fichier(FILE)


def test_a_comment_typed_but_not_yet_added_is_kept_when_the_action_is_saved(wiki):
    page, panel = open_action(wiki)

    panel.get_by_label("Écrire un commentaire").fill("Oublié de valider")
    panel.get_by_role("button", name="Enregistrer l'action").click()

    saved(wiki, FILE, "Oublié de valider")


def test_a_new_action_has_no_comments_section(wiki):
    page = open_board(wiki)
    page.get_by_role("button", name="Ajouter une action").first.click()

    expect(page.locator("dialog.crm-dialog").get_by_label("Écrire un commentaire")).to_have_count(0)


def test_the_card_of_an_action_with_a_description_shows_its_mark(wiki):
    page = open_board(wiki)
    wiki.ecrire(FILE, wiki.fichier(FILE) + "Pour 3 postes.\n")
    page.reload()

    expect(page.locator(".kanban-card").first.locator(".kanban-badge-description")).to_have_count(1)

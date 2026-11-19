"""Kanban : l'échéance facultative d'une carte, avec les pastilles de retard du CRM (jamais pour la dernière colonne)."""

from datetime import timedelta

from playwright.sync_api import expect

from tests.fakes import FIXED_DAY
from tests.navigateur.test_tableaux import FILE, column, open_board
from datetime import date

DAY = date.fromisoformat(FIXED_DAY)  # le jour du navigateur et du serveur de test


def ago(days):
    return (DAY - timedelta(days=days)).isoformat()


def due_of(wiki, title):
    for _ in range(50):
        if f"### {title} <!-- échéance: " in wiki.fichier(FILE):
            return
        wiki.page.wait_for_timeout(100)
    assert f"### {title} <!-- échéance: " in wiki.fichier(FILE)


def test_a_card_gets_a_due_day_from_its_window_and_shows_it(wiki):
    page = open_board(wiki, "## À faire\n\n### Livrer\n\n## Fait\n")
    page.locator(".kanban-card", has_text="Livrer").click()
    dialog = page.locator("dialog.kanban-dialog[open]")

    dialog.get_by_label("Échéance").fill((DAY + timedelta(days=5)).isoformat())

    due_of(wiki, "Livrer")
    assert f"### Livrer <!-- échéance: {(DAY + timedelta(days=5)).isoformat()} -->" in wiki.fichier(FILE)
    expect(column(page, "À faire").locator(".kanban-due")).to_have_text((DAY + timedelta(days=5)).isoformat())


def test_a_late_card_and_a_card_due_today_carry_the_flags_of_the_crm(wiki):
    page = open_board(wiki, f"## À faire\n\n### Relancer <!-- échéance: {ago(3)} -->\n\n### Envoyer <!-- échéance: {FIXED_DAY} -->\n\n## Fait\n")

    todo = column(page, "À faire")
    expect(todo.locator(".kanban-card", has_text="Relancer").locator(".kanban-due.late")).to_have_text("En retard de 3 jours")
    expect(todo.locator(".kanban-card", has_text="Envoyer").locator(".kanban-due.today")).to_have_text("À faire aujourd'hui")


def test_a_card_of_the_last_column_is_never_late(wiki):
    page = open_board(wiki, f"## À faire\n\n## Fait\n\n### Livré <!-- échéance: {ago(10)} -->\n")

    done = column(page, "Fait").locator(".kanban-card", has_text="Livré")
    expect(done.locator(".kanban-due")).to_have_text(ago(10))
    expect(done.locator(".kanban-due.late")).to_have_count(0)


def test_clearing_the_due_day_removes_it(wiki):
    page = open_board(wiki, f"## À faire\n\n### Relancer <!-- échéance: {ago(3)} -->\n")
    page.locator(".kanban-card", has_text="Relancer").click()

    page.locator("dialog.kanban-dialog[open]").get_by_label("Échéance").fill("")

    for _ in range(50):
        if "échéance" not in wiki.fichier(FILE):
            break
        page.wait_for_timeout(100)
    assert "échéance" not in wiki.fichier(FILE)

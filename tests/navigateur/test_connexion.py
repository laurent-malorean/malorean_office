"""Connexion : rien n'est visible sans être connecté."""

import pytest
from playwright.sync_api import Browser, expect

from tests.navigateur.conftest import LOGIN, PASSWORD


@pytest.fixture
def anonyme(browser: Browser, serveur, wiki):
    """Une page dans un navigateur séparé, jamais connecté."""
    context = browser.new_context(viewport={"width": 1200, "height": 900})
    page = context.new_page()
    yield page
    context.close()


def se_connecter(page, login=LOGIN, password=PASSWORD):
    page.fill("#login-name", login)
    page.fill("#login-password", password)
    page.click("#login-form button")


def test_the_login_screen_is_shown_without_a_session(anonyme, serveur):
    anonyme.goto(f"{serveur}/#/exemple1/accueil/listes")

    expect(anonyme.locator("#login-screen")).to_be_visible()
    expect(anonyme.locator("#login-name")).to_be_focused()
    expect(anonyme.locator(".blocks")).to_have_count(0)


def test_a_wrong_password_is_refused(anonyme, serveur):
    anonyme.goto(f"{serveur}/#/exemple1/accueil")

    se_connecter(anonyme, password="faux")

    expect(anonyme.locator("#login-error")).to_have_text("Identifiant ou mot de passe incorrect.")
    expect(anonyme.locator("#login-screen")).to_be_visible()


def test_logging_in_opens_the_requested_page(anonyme, serveur):
    anonyme.goto(f"{serveur}/#/exemple1/accueil/listes")

    se_connecter(anonyme)

    expect(anonyme.locator("#login-screen")).to_be_hidden()
    expect(anonyme.locator("h1")).to_have_text("Listes")
    expect(anonyme.locator("#session-login")).to_have_text(LOGIN)


def test_logging_out_hides_everything_and_closes_the_api(wiki):
    page = wiki.ouvrir("accueil", "Accueil")
    expect(page.locator("#session-login")).to_have_text(LOGIN)

    page.click("#logout-button")

    expect(page.locator("#login-screen")).to_be_visible()
    assert page.request.get(f"{wiki.base}/api/workspaces").status == 401

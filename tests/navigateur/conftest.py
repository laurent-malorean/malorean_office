"""Tests dans un vrai navigateur (Playwright).

Un serveur du wiki tourne pendant toute la session sur une racine temporaire ;
avant chaque test, cette racine est remise à l'identique du jeu de données figé (tests/donnees).
Les données réelles du projet ne sont jamais touchées.
"""

from __future__ import annotations

import shutil
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import Page, expect

from tests.fakes import FIXED_DAY
from wiki.application.clock import SYSTEM_CLOCK
from wiki.infrastructure.accounts import FileAccounts
from wiki.main import build_app

DONNEES = Path(__file__).parents[1] / "donnees"
LOGIN, PASSWORD = "testeur", "mot-de-passe-de-test"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    here = Path(__file__).parent
    for item in items:
        if here in Path(item.fspath).parents:
            item.add_marker(pytest.mark.navigateur)


@pytest.fixture(scope="session", autouse=True)
def jour_fige():
    """Le serveur de la session (dans ce processus) lit un jour fixe : les dates des tests ne dépendent pas de l'heure de la
    machine (le navigateur a le même jour, voir la fixture wiki)."""
    today, now = SYSTEM_CLOCK.today, SYSTEM_CLOCK.now
    SYSTEM_CLOCK.today = lambda: FIXED_DAY
    SYSTEM_CLOCK.now = lambda: f"{FIXED_DAY} 12:00"
    yield
    SYSTEM_CLOCK.today, SYSTEM_CLOCK.now = today, now


@pytest.fixture(scope="session")
def racine(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("workspaces")


@pytest.fixture(scope="session")
def serveur(racine: Path, tmp_path_factory: pytest.TempPathFactory):
    secrets = tmp_path_factory.mktemp("secrets")
    FileAccounts(secrets / "comptes.txt").save(LOGIN, PASSWORD)
    app = build_app(workspaces_root=racine, accounts_path=secrets / "comptes.txt", env_file=secrets / ".env")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join()


class Wiki:
    """Accès au wiki de test : navigation dans le navigateur et lecture des fichiers."""

    def __init__(self, base: str, racine: Path, page: Page) -> None:
        self.base = base
        self.racine = racine
        self.page = page

    def ouvrir(self, chemin: str, titre: str, workspace: str = "exemple1") -> Page:
        self.page.goto(f"{self.base}/#/{workspace}/{chemin}")
        expect(self.page.locator("h1")).to_have_text(titre)
        return self.page

    def fichier(self, chemin: str, workspace: str = "exemple1") -> str:
        return (self.racine / workspace / "wiki" / chemin).read_text(encoding="utf-8")

    def ecrire(self, chemin: str, contenu: str, workspace: str = "exemple1") -> None:
        path = self.racine / workspace / "wiki" / chemin
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contenu, encoding="utf-8")

    def corps(self, chemin: str) -> str:
        """Le Markdown du fichier sans son en-tête."""
        return self.fichier(chemin).split("---\n", 2)[2]

    def bloc(self, position: int):
        return self.page.locator(f'.blocks [data-block="{position}"]')


def effacer(entry: Path) -> None:
    """Le serveur, partagé entre les tests, peut encore enregistrer une version du test précédent (commit git dans le
    workspace) : on réessaie le temps qu'il finisse."""
    for _ in range(50):
        try:
            shutil.rmtree(entry) if entry.is_dir() else entry.unlink()
            return
        except OSError:
            time.sleep(0.1)
    shutil.rmtree(entry) if entry.is_dir() else entry.unlink()


@pytest.fixture
def wiki(serveur: str, racine: Path, page: Page):
    for entry in racine.iterdir():
        effacer(entry)
    # Les fichiers cachés ajoutés par le système (.DS_Store du Finder…) ne font pas partie des données.
    shutil.copytree(DONNEES, racine, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".*"))
    page.set_viewport_size({"width": 1200, "height": 900})
    page.clock.set_fixed_time(f"{FIXED_DAY}T12:00:00")
    page.on("dialog", lambda dialog: dialog.accept())
    erreurs: list[str] = []
    page.on("pageerror", lambda error: erreurs.append(str(error)))
    # Connexion : le cookie de session est partagé avec le navigateur de la page.
    assert page.request.post(f"{serveur}/api/connexion", data={"login": LOGIN, "password": PASSWORD}).ok
    yield Wiki(serveur, racine, page)
    assert erreurs == [], f"erreurs JavaScript : {erreurs}"

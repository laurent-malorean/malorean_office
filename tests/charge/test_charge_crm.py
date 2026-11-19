"""Tenue à la taille cible pour le CRM, dans un workspace de 10 000 pages : « Ma journée » (tous les CRM du workspace), la
lecture d'un CRM de 500 actions, l'historique d'une action de 20 versions. Mêmes durées maximales que test_charge.py."""

import pytest

from tests.charge.conftest import WORKSPACE, mesurer
from wiki.application.crm import AddAction, CreateCrm, CreatePerson, NewAction, OpenCrm
from wiki.application.crm_day import OpenDay
from wiki.application.crm_history import ActionHistory
from wiki.application.reading import OpenPage
from wiki.domain.model import PageId
from wiki.infrastructure.git_history import GitHistory

UNE_REQUETE = 2.0
PERSONNES, ACTIONS = 20, 500
CRM = PageId.parse("accueil/clients")


@pytest.fixture(scope="module")
def crm(repo):
    """Un CRM de 20 personnes et 500 actions (une sur deux en retard), sous la page d'accueil du workspace de charge."""
    accueil = PageId.parse("accueil")
    CreateCrm(repo)(WORKSPACE, accueil, "Clients", 0, OpenPage(repo)(WORKSPACE, accueil).page.version)
    for p in range(PERSONNES):
        CreatePerson(repo)(WORKSPACE, CRM, f"Personne {p}", {})
    add = AddAction(repo)
    for a in range(ACTIONS):
        person = CRM.child("personnes").child(f"personne-{a % PERSONNES}")
        day = "2020-01-01" if a % 2 else "2099-01-01"
        add(WORKSPACE, person, NewAction(direction="IN", date=day, title=f"Action {a}"), "charge")
    return CRM


def test_my_day_over_the_workspace_crms(repo, crm):
    day = mesurer("Ma journée (1 CRM de 500 actions)", UNE_REQUETE, lambda: OpenDay(repo)(WORKSPACE))
    assert len(day.crms) == 1 and len(day.crms[0].actions) == ACTIONS // 2


def test_read_a_crm_of_five_hundred_actions(repo, crm):
    view = mesurer("lire un CRM de 500 actions", UNE_REQUETE, lambda: OpenCrm(repo)(WORKSPACE, crm))
    assert len(view.actions) == ACTIONS


def test_the_history_of_an_action_of_twenty_versions(repo, racine, crm):
    history = GitHistory(racine)
    action = next(a.id for a in OpenCrm(repo)(WORKSPACE, crm).actions)
    path = racine / WORKSPACE / "wiki" / f"{action}.md"
    history.record(WORKSPACE, "charge", "Créée", [action])
    for i in range(20):
        path.write_text(path.read_text(encoding="utf-8").replace("statut: TODO", "statut: Progress") if i % 2 == 0
                        else path.read_text(encoding="utf-8").replace("statut: Progress", "statut: TODO"), encoding="utf-8")
        history.record(WORKSPACE, "charge", f"Changée {i}", [action])

    lines = mesurer("historique d'une action de 20 versions", UNE_REQUETE, lambda: ActionHistory(repo, history)(WORKSPACE, action))
    assert len(lines) == 21

"""Tenue à la taille cible pour le CRM, dans un workspace de 10 000 pages : « Ma journée » (tous les CRM du workspace), la
lecture d'un CRM de 500 actions. Mêmes durées maximales que test_charge.py."""

import pytest

from tests.charge.conftest import WORKSPACE, mesurer
from wiki.application.crm import AddAction, CreateCrm, CreatePerson, NewAction, OpenCrm
from wiki.application.crm_day import OpenDay
from wiki.application.reading import OpenPage
from wiki.domain.model import PageId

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
        add(WORKSPACE, person, NewAction(date=day, title=f"Action {a}"), "charge")
    return CRM


def test_my_day_over_the_workspace_crms(repo, crm):
    day = mesurer("Ma journée (1 CRM de 500 actions)", UNE_REQUETE, lambda: OpenDay(repo)(WORKSPACE))
    assert len(day.crms) == 1 and len(day.crms[0].actions) == ACTIONS // 2


def test_read_a_crm_of_five_hundred_actions(repo, crm):
    view = mesurer("lire un CRM de 500 actions", UNE_REQUETE, lambda: OpenCrm(repo)(WORKSPACE, crm))
    assert len(view.actions) == ACTIONS

"""CRM : une action (IN, OUT) avec un statut, une page à elle ; ses champs sont les propriétés de sa page, sa description
son texte. Règles de création, de modification et ordre d'affichage."""

import pytest

from wiki.domain.crm import (
    Action,
    InvalidAction,
    action_of,
    action_properties,
    initial_status,
    is_open,
    ordered,
    updated,
)
from wiki.domain.model import Page, PageId, Property


def action(**fields):
    base = {"direction": "OUT", "status": "Done", "date": "2026-10-26", "title": "Appel pour proposer une démo"}
    return Action(**{**base, **fields})


def test_an_action_has_a_direction_a_status_a_date_and_a_title():
    a = action(channel="appel", description="Intéressé.\n", author="laurent", company="Globex", person="jean-dupont")

    assert (a.direction, a.status, a.date, a.title) == ("OUT", "Done", "2026-10-26", "Appel pour proposer une démo")
    assert (a.channel, a.description, a.author, a.company, a.person) == ("appel", "Intéressé.", "laurent", "Globex", "jean-dupont")


@pytest.mark.parametrize("fields", [
    {"direction": "SIDE"},
    {"status": "Fini"},
    {"date": "2026-10-32"},
    {"date": "26/10/2026"},
    {"title": "  "},
    {"channel": "pigeon"},
])
def test_an_action_refuses_what_is_not_allowed(fields):
    with pytest.raises(InvalidAction):
        action(**fields)


def test_a_title_holds_on_one_line():
    assert action(title="Appel\n  pour  une démo").title == "Appel pour une démo"


def test_an_in_action_is_born_todo_an_out_action_done_unless_chosen():
    assert initial_status("IN", "Done") == "TODO"
    assert initial_status("OUT") == "Done"
    assert initial_status("OUT", "WaitingFor") == "WaitingFor"


def test_todo_progress_and_waiting_for_are_open():
    assert [is_open(s) for s in ("TODO", "Progress", "WaitingFor", "Done", "Cancel")] == [True, True, True, False, False]


def test_actions_are_shown_open_first_then_closed_each_from_the_most_recent():
    actions = [action(date=d, status=s) for d, s in
               [("2026-10-01", "Done"), ("2026-10-20", "TODO"), ("2026-10-10", "Cancel"), ("2026-10-05", "WaitingFor")]]

    assert [(a.date, a.status) for a in ordered(actions)] == [
        ("2026-10-20", "TODO"), ("2026-10-05", "WaitingFor"), ("2026-10-10", "Cancel"), ("2026-10-01", "Done"),
    ]


def test_an_updated_action_keeps_its_author_company_and_person():
    before = action(author="laurent", company="Globex", person="jean-dupont")

    after = updated(before, action(status="Cancel", title="Démo annulée", author="marie", company="Acme", person="x"))

    assert after == action(status="Cancel", title="Démo annulée", author="laurent", company="Globex", person="jean-dupont")


def test_an_action_is_the_properties_and_text_of_its_page():
    a = action(channel="appel", description="Intéressé.", author="laurent", company="NODATA", person="jean-dupont")

    properties = action_properties(a)
    page = Page(PageId.parse("accueil/clients/actions/x"), a.title, (), markdown="Intéressé.\n",
                properties=tuple(Property(k, v) for k, v in properties.items()))

    assert list(properties.items()) == [
        ("type", "crm-action"), ("personne", "[[jean-dupont]]"), ("sens", "OUT"), ("statut", "Done"),
        ("date", "2026-10-26"), ("canal", "appel"), ("auteur", "laurent"), ("entreprise", "NODATA"),
    ]
    assert action_of(page) == a


def test_a_page_with_an_unreadable_action_raises():
    page = Page(PageId.parse("accueil/clients/actions/x"), "X", (), properties=(Property("statut", "Fini"),))

    with pytest.raises(InvalidAction):
        action_of(page)

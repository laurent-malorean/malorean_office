"""CRM : une personne et ses actions (IN, OUT), chacune avec un statut ; règles de création et ordre d'affichage."""

import pytest

from wiki.domain.crm import (
    Action,
    InvalidAction,
    Person,
    add_action,
    delete_action,
    initial_status,
    is_open,
    update_action,
)


def action(**fields):
    base = {"direction": "OUT", "status": "Done", "date": "2026-10-26", "title": "Appel pour proposer une démo"}
    return Action(**{**base, **fields})


def test_an_action_has_a_direction_a_status_a_date_and_a_title():
    a = action(channel="appel", description="Intéressé.\n", author="laurent", company="Globex")

    assert (a.direction, a.status, a.date, a.title) == ("OUT", "Done", "2026-10-26", "Appel pour proposer une démo")
    assert (a.channel, a.description, a.author, a.company) == ("appel", "Intéressé.", "laurent", "Globex")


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


def test_actions_are_kept_open_first_then_closed_each_from_the_most_recent():
    person = Person()
    for date, status in [("2026-10-01", "Done"), ("2026-10-20", "TODO"), ("2026-10-10", "Cancel"), ("2026-10-05", "WaitingFor")]:
        person = add_action(person, action(date=date, status=status, title=f"Action du {date}"))

    assert [(a.date, a.status) for a in person.actions] == [
        ("2026-10-20", "TODO"), ("2026-10-05", "WaitingFor"), ("2026-10-10", "Cancel"), ("2026-10-01", "Done"),
    ]


def test_an_updated_action_keeps_its_author_and_company():
    person = add_action(Person("Notes."), action(author="laurent", company="Globex"))

    person = update_action(person, 0, action(status="Cancel", title="Démo annulée", author="marie", company="Acme"))

    assert person.notes == "Notes."
    assert person.actions == (action(status="Cancel", title="Démo annulée", author="laurent", company="Globex"),)


def test_an_action_is_deleted_by_its_place():
    person = add_action(add_action(Person(), action(date="2026-10-01")), action(date="2026-10-02"))

    assert [a.date for a in delete_action(person, 0).actions] == ["2026-10-01"]
    with pytest.raises(InvalidAction):
        delete_action(person, 5)

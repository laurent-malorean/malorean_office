"""Les personnes d'une action : zéro, une ou plusieurs, chacune avec son entreprise du moment (format commun,
docs/format-crm.md § 4.4). Écrites `personnes: ['[[jean-dupont]] · [[acme]]', '[[marie-durand]]']` ; sans « · », la personne
était dans NODATA."""

import pytest

from wiki.domain.crm import (
    Action,
    ActionPerson,
    InvalidAction,
    action_from,
    action_properties,
    person_entry,
    person_from,
)


def action(**fields):
    base = {"direction": "", "status": "TODO", "date": "2026-11-24", "title": "Demande de devis"}
    return Action(**{**base, **fields})


def test_a_person_of_an_action_is_written_with_its_company_of_the_moment_and_read_back():
    assert person_entry(ActionPerson("jean-dupont", "acme")) == "[[jean-dupont]] · [[acme]]"
    assert person_entry(ActionPerson("marie-durand")) == "[[marie-durand]]"  # NODATA : rien après la personne
    assert person_from("[[jean-dupont]] · [[acme]]") == ActionPerson("jean-dupont", "acme")
    assert person_from(" [[marie-durand]] ") == ActionPerson("marie-durand")
    assert person_from("n'importe quoi") is None


def test_an_action_has_no_person_one_or_several_without_duplicates():
    assert action().persons == ()
    a = action(persons=(ActionPerson("jean-dupont", "acme"), ActionPerson("marie-durand"), ActionPerson("jean-dupont", "globex")))

    assert a.persons == (ActionPerson("jean-dupont", "acme"), ActionPerson("marie-durand"))


def test_the_persons_of_an_action_are_one_list_property_and_an_action_without_person_has_none():
    a = action(persons=(ActionPerson("jean-dupont", "acme"), ActionPerson("marie-durand")))

    properties = action_properties(a)

    assert properties["personnes"] == ["[[jean-dupont]] · [[acme]]", "[[marie-durand]]"]
    assert "personnes" not in action_properties(action())
    assert not {"personne", "entreprise"} & set(properties)


def test_the_persons_are_read_from_a_list_or_from_the_text_the_page_shows():
    a = action(persons=(ActionPerson("jean-dupont", "acme"), ActionPerson("marie-durand")))
    properties = action_properties(a)

    assert action_from(properties, a.title, "").persons == a.persons
    flat = {**properties, "personnes": ", ".join(properties["personnes"])}  # une page lue par le wiki montre la liste en texte
    assert action_from(flat, a.title, "").persons == a.persons


def test_an_action_written_by_an_older_version_has_its_person_and_the_company_of_the_action():
    old = {"personne": "[[jean-dupont]]", "entreprise": "acme", "statut": "TODO", "date": "2026-11-24"}

    assert action_from(old, "Devis", "").persons == (ActionPerson("jean-dupont", "acme"),)
    assert action_from({**old, "entreprise": "NODATA"}, "Devis", "").persons == (ActionPerson("jean-dupont"),)
    assert action_from({**old, "personne": ""}, "Devis", "").persons == ()


def test_a_person_without_a_name_is_refused():
    with pytest.raises(InvalidAction):
        action(persons=(ActionPerson(" "),))

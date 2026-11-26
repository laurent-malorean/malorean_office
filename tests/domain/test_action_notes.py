"""Les notes liées d'une action : des notes (pages ordinaires) du workspace, désignées par leur titre, `notes: ['[[titre]]']`."""

from wiki.domain.crm import Action, action_from, action_properties


def action(**fields):
    base = {"status": "TODO", "date": "2026-11-24", "title": "Demande de devis"}
    return Action(**{**base, **fields})


def test_an_action_has_no_linked_note_one_or_several_without_duplicates_nor_empty_titles():
    assert action().notes == ()
    assert action(notes=("Cahier des charges", " Plan  de la salle ", "cahier des charges", " ")).notes == ("Cahier des charges", "Plan de la salle")


def test_the_linked_notes_are_one_list_property_written_with_their_titles_as_links():
    a = action(notes=("Cahier des charges", "Plan de la salle"))

    assert action_properties(a)["notes"] == ["[[Cahier des charges]]", "[[Plan de la salle]]"]
    assert "notes" not in action_properties(action())


def test_the_linked_notes_are_read_from_a_list_or_from_the_text_the_page_shows():
    properties = action_properties(action(notes=("Cahier des charges", "Plan de la salle, version 2")))

    assert action_from(properties, "T", "").notes == ("Cahier des charges", "Plan de la salle, version 2")
    flat = {**properties, "notes": ", ".join(properties["notes"])}
    assert action_from(flat, "T", "").notes == ("Cahier des charges", "Plan de la salle, version 2")

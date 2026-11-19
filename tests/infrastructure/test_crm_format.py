"""Format d'une personne du CRM : ses champs en propriétés, ses notes, puis ## Actions et une action par ### ."""

from wiki.domain.crm import Action, Person
from wiki.infrastructure.markdown_fs.crm_format import person_file, read_person

FILE = """---
title: Jean Dupont
type: crm-personne
fonction: Responsable maintenance
---
Notes libres sur **Jean**.

## Actions

### 2026-10-20 · IN · TODO · Demande de devis pour 3 postes
<!-- canal: e-mail · auteur: marie · entreprise: NODATA -->

### 2026-10-02 · OUT · Done · Appel pour proposer une démo
<!-- canal: appel · auteur: laurent · entreprise: NODATA -->
Intéressé par une démo.

Rappeler en novembre.
"""

PERSON = Person(
    "Notes libres sur **Jean**.",
    (
        Action("IN", "TODO", "2026-10-20", "Demande de devis pour 3 postes", "e-mail", "", "marie", "NODATA"),
        Action("OUT", "Done", "2026-10-02", "Appel pour proposer une démo", "appel",
               "Intéressé par une démo.\n\nRappeler en novembre.", "laurent", "NODATA"),
    ),
)


def test_a_person_is_read_from_its_file():
    assert read_person(FILE) == PERSON


def test_a_person_is_written_back_identically_header_kept():
    assert person_file(FILE, PERSON) == FILE


def test_an_empty_person_has_its_actions_heading():
    assert person_file("---\ntitle: Marie\n---\n", Person()) == "---\ntitle: Marie\n---\n## Actions\n"
    assert read_person("---\ntitle: Marie\n---\n## Actions\n") == Person()


def test_an_action_without_its_comment_is_still_read():
    person = read_person("## Actions\n\n### 2026-10-02 · OUT · Done · Appel\nCourt.\n")

    assert person.actions == (Action("OUT", "Done", "2026-10-02", "Appel", description="Court."),)


def test_a_heading_that_is_not_an_action_is_kept_as_text_never_lost():
    """Une action mal écrite à la main (statut inconnu) reste dans le fichier, en texte de l'action d'avant."""
    file = "## Actions\n\n### 2026-10-20 · IN · TODO · Devis\n\n### 2026-10-02 · OUT · Fini · Appel\nCourt.\n"

    person = read_person(file)

    assert len(person.actions) == 1
    assert "### 2026-10-02 · OUT · Fini · Appel" in person.actions[0].description
    assert "### 2026-10-02 · OUT · Fini · Appel\nCourt." in person_file("", person)


def test_a_person_without_actions_heading_has_only_notes():
    assert read_person("---\ntitle: Jean\n---\nNotes.\n") == Person("Notes.")

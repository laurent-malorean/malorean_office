"""Format d'une action du CRM : une page à elle ; ses champs en propriétés (lisibles et filtrables dans Obsidian), sa
description en texte. Les propriétés ajoutées à la main sont gardées. L'entreprise et le parcours d'une personne :
deux lignes de l'en-tête de sa page."""

from wiki.domain.crm import Action, Career, Stint
from wiki.infrastructure.markdown_fs.crm_format import action_file, career_file, read_action, read_career

FILE = """---
title: Demande de devis
type: crm-action
personne: '[[jean-dupont]]'
sens: IN
statut: TODO
date: '2026-10-20'
canal: e-mail
auteur: marie
entreprise: NODATA
---
Pour **3** postes.
"""

ACTION = Action("IN", "TODO", "2026-10-20", "Demande de devis", "e-mail", "Pour **3** postes.", "marie", "NODATA", "jean-dupont")


def test_an_action_is_read_from_its_file():
    assert read_action(FILE) == ACTION


def test_a_new_action_file_is_written_whole():
    assert action_file("", ACTION) == FILE


def test_a_changed_action_rewrites_its_fields_in_place_and_keeps_the_others():
    file = FILE.replace("entreprise: NODATA\n", "entreprise: NODATA\npriorite: haute\n")
    changed = Action("IN", "Done", "2026-10-21", "Devis envoyé", "", "", "marie", "NODATA", "jean-dupont")

    assert action_file(file, changed) == (
        "---\ntitle: Devis envoyé\ntype: crm-action\npersonne: '[[jean-dupont]]'\nsens: IN\nstatut: Done\n"
        "date: '2026-10-21'\ncanal:\nauteur: marie\nentreprise: NODATA\npriorite: haute\n---\n"
    )


# --- L'entreprise et le parcours d'une personne, dans l'en-tête de sa page ---

PERSON = """---
title: Jean Dupont
type: crm-personne
fonction: Acheteur
entreprise: '[[globex]]'
parcours: ['[[acme]] · 2024-01-10 → 2026-03-01', '[[globex]] · 2026-03-01 →']
---
Notes.
"""

CAREER = Career("globex", (Stint("acme", "2024-01-10", "2026-03-01"), Stint("globex", "2026-03-01")))


def test_a_career_is_read_from_the_header_of_the_person():
    assert read_career(PERSON) == CAREER
    assert read_career("---\ntitle: Jean\ntype: crm-personne\n---\n") == Career()


def test_a_career_is_written_in_place_notes_and_other_fields_kept():
    alone = PERSON.replace("entreprise: '[[globex]]'\nparcours: ['[[acme]] · 2024-01-10 → 2026-03-01', '[[globex]] · 2026-03-01 →']\n", "")

    assert career_file(alone, CAREER) == PERSON


def test_a_person_back_to_nodata_has_no_company_line_but_keeps_its_career():
    nodata = Career("", (Stint("acme", "2024-01-10", "2026-03-01"),))

    assert career_file(PERSON, nodata) == (
        "---\ntitle: Jean Dupont\ntype: crm-personne\nfonction: Acheteur\n"
        "parcours: ['[[acme]] · 2024-01-10 → 2026-03-01']\n---\nNotes.\n"
    )

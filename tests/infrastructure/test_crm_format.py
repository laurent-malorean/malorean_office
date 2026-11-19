"""Format d'une action du CRM : une page à elle ; ses champs en propriétés (lisibles et filtrables dans Obsidian), sa
description en texte. Les propriétés ajoutées à la main sont gardées."""

from wiki.domain.crm import Action
from wiki.infrastructure.markdown_fs.crm_format import action_file, read_action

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

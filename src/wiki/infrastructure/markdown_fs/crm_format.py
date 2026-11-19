"""Une action du CRM en Markdown : une page à elle, lisible telle quelle (et dans Obsidian). Ses champs sont des
propriétés de l'en-tête (filtrables dans Obsidian), sa description le corps :

    ---
    title: Demande de devis
    type: crm-action
    personne: "[[jean-dupont]]"
    sens: IN
    statut: TODO
    date: '2026-10-20'
    canal: e-mail
    auteur: marie
    entreprise: NODATA
    ---
    Pour 3 postes.

Écrire une action ne remplace que ses lignes dans l'en-tête : les propriétés ajoutées à la main restent.
"""

from __future__ import annotations

from wiki.domain.crm import Action, action_from, action_properties
from wiki.infrastructure.markdown_fs.front_matter import with_property, with_title
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header


def read_action(file: str) -> Action:
    meta, body = split_front_matter(file)
    properties = {str(name): "" if value is None else str(value) for name, value in meta.items()}
    return action_from(properties, properties.get("title", ""), body)


def action_file(file: str, action: Action) -> str:
    header, _ = split_header(file)
    header = with_title(header, action.title)
    for name, value in action_properties(action).items():
        header = with_property(header, name, value)
    return header + (f"{action.description}\n" if action.description else "")

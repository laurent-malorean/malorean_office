"""Une personne du CRM en Markdown, dans un seul fichier lisible tel quel (et dans Obsidian). Ses champs sont des
propriétés de l'en-tête ; le corps :

    Notes libres sur la personne.                       ← ses notes, jusqu'à « ## Actions »
    ## Actions
    ### 2026-10-26 · OUT · Done · Appel pour une démo   ← une action : date · sens · statut · titre
    <!-- canal: appel · auteur: laurent · entreprise: Globex -->   (invisible dans Obsidian en lecture)
    Sa description, en Markdown.

Un titre ### qui n'est pas une action (statut inconnu…) reste du texte de l'action d'avant : rien ne se perd.
"""

from __future__ import annotations

import re

from wiki.domain.crm import Action, InvalidAction, Person
from wiki.infrastructure.markdown_fs.markdown_parser import split_header

_ACTIONS = re.compile(r"^##[ \t]+Actions[ \t]*$", re.IGNORECASE)
_ACTION = re.compile(r"^###[ \t]+(\S+)[ \t]+·[ \t]+(\S+)[ \t]+·[ \t]+(\S+)[ \t]+·[ \t]+(.+?)[ \t]*$")
_INFO = re.compile(r"^<!--(.*)-->[ \t]*$")
# Les informations d'une action écrites dans son commentaire : le nom dans le fichier → le champ.
_FIELDS = {"canal": "channel", "auteur": "author", "entreprise": "company"}


def read_person(file: str) -> Person:
    _, body = split_header(file)
    lines = body.split("\n")
    start = next((i for i, line in enumerate(lines) if _ACTIONS.match(line)), len(lines))
    notes = lines[:start]
    actions: list[dict] = []
    for line in lines[start + 1:]:
        heading = _ACTION.match(line)
        if heading and (action := _action(heading)):
            actions.append(action)
        elif actions and len(actions[-1]["description"]) == 0 and not actions[-1]["infos"] and (info := _INFO.match(line)):
            actions[-1]["infos"] = True
            actions[-1]["fields"].update(_infos(info[1]))
        elif actions:
            actions[-1]["description"].append(line)
        else:
            notes.append(line)
    return Person("\n".join(notes), tuple(
        Action(**a["fields"], description="\n".join(a["description"])) for a in actions
    ))


def _action(heading: re.Match) -> dict | None:
    fields = {"date": heading[1], "direction": heading[2], "status": heading[3], "title": heading[4]}
    try:
        Action(**fields)
    except InvalidAction:
        return None
    return {"fields": fields, "description": [], "infos": False}


def _infos(comment: str) -> dict[str, str]:
    found = {}
    for part in comment.split("·"):
        name, _, value = part.partition(":")
        if (field := _FIELDS.get(name.strip().lower())) and value.strip():
            found[field] = value.strip()
    return found


def person_file(file: str, person: Person) -> str:
    """Le fichier de la personne, mis à jour : l'en-tête reste, le corps est réécrit."""
    header, _ = split_header(file)
    parts = [*([person.notes] if person.notes else []), "## Actions", *map(_action_text, person.actions)]
    return header + "\n\n".join(parts) + "\n"


def _action_text(action: Action) -> str:
    text = f"### {action.date} · {action.direction} · {action.status} · {action.title}"
    infos = [f"{name}: {getattr(action, field)}" for name, field in _FIELDS.items() if getattr(action, field)]
    if infos:
        text += f"\n<!-- {' · '.join(infos)} -->"
    return text + (f"\n{action.description}" if action.description else "")

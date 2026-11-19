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

Le parcours d'une personne (type crm-personne) : deux lignes de l'en-tête de sa page, son entreprise et la liste de
ses passages (« parcours: ['[[acme]] · 2024-01-10 → 2026-03-01', '[[globex]] · 2026-03-01 →'] ») ; le reste de la
page (champs, notes) n'est pas touché.
"""

from __future__ import annotations

from wiki.domain.crm import (
    CAREER_PROPERTY, COLOR_PROPERTY, DEFAULT_STEPS, STEPS_PROPERTY, COMPANY_PROPERTY, NODATA, OPTIONAL_ACTION_PROPERTIES, PROJECT_TYPE, Action, Career, Project, action_from,
    action_properties, palette_color, stint_from, stint_text,
)
from wiki.domain.card_body import card_body
from wiki.domain.model import TYPE_PROPERTY
from wiki.infrastructure.markdown_fs.front_matter import with_property, with_title, with_yaml_property, without_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header


def read_action(file: str) -> Action:
    meta, body = split_front_matter(file)
    properties = {str(name): "" if value is None else str(value) for name, value in meta.items()}
    return action_from(properties, properties.get("title", ""), body)


def action_file(file: str, action: Action) -> str:
    header, _ = split_header(file)
    header = with_title(header, action.title)
    properties = action_properties(action)
    for name, value in properties.items():
        header = with_property(header, name, value)
    for name in OPTIONAL_ACTION_PROPERTIES:  # absente de l'action : retirée de la page
        if name not in properties:
            header = without_property(header, name)
    body = card_body(action.description, action.checklists, action.comments)
    return header + (f"{body}\n" if body else "")


def read_project(file: str) -> Project:
    meta, _ = split_front_matter(file)
    return Project(str(meta.get("title") or ""), palette_color(str(meta.get(COLOR_PROPERTY) or "")))


def project_file(file: str, project: Project) -> str:
    """Le fichier d'un projet : son titre et sa couleur réécrits en place, le reste de la page gardé."""
    header, body = split_header(file)
    header = with_property(with_title(header, project.title), TYPE_PROPERTY, PROJECT_TYPE)
    return with_property(header, COLOR_PROPERTY, project.color) + body


def read_steps(file: str) -> tuple[str, ...]:
    """Les étapes d'un CRM (la propriété « etapes » de sa page, dans l'ordre de ses colonnes) ; celles par défaut tant qu'il
    n'a pas choisi les siennes."""
    meta, _ = split_front_matter(file)
    if STEPS_PROPERTY not in meta:
        return DEFAULT_STEPS
    steps = meta[STEPS_PROPERTY] or []
    return tuple(str(s) for s in (steps if isinstance(steps, list) else [steps]))


def steps_file(file: str, steps: tuple[str, ...]) -> str:
    """La page du CRM avec ses étapes dans l'en-tête ; le reste de la page est gardé."""
    header, body = split_header(file)
    return with_yaml_property(header, STEPS_PROPERTY, list(steps)) + body


def read_career(file: str) -> Career:
    meta, _ = split_front_matter(file)
    company = str(meta.get(COMPANY_PROPERTY) or "").strip().removeprefix("[[").removesuffix("]]").strip()
    stints = meta.get(CAREER_PROPERTY) or []
    stints = stints if isinstance(stints, list) else [stints]  # un seul passage écrit à la main, sans liste
    company = "" if company == NODATA else company
    return Career(company, tuple(s for s in (stint_from(str(t)) for t in stints if t) if s))


def career_file(file: str, career: Career) -> str:
    header, body = split_header(file)
    header = with_property(header, COMPANY_PROPERTY, f"[[{career.company}]]") if career.company else without_property(header, COMPANY_PROPERTY)
    stints = [stint_text(s) for s in career.stints]
    header = with_yaml_property(header, CAREER_PROPERTY, stints) if stints else without_property(header, CAREER_PROPERTY)
    return header + body

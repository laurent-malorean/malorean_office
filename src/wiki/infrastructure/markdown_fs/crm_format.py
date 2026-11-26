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
from wiki.infrastructure.markdown_fs.card_page_format import rewritten_page, same_value, updated_header
from wiki.infrastructure.markdown_fs.front_matter import with_yaml_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header
from wiki.infrastructure.markdown_fs.title_line import split_title, with_heading_title, without_legacy_title


def read_action(file: str) -> Action:
    meta, body = split_front_matter(file)
    title, text = split_title(meta, body, "")
    properties = {str(name): value if isinstance(value, list) else "" if value is None else str(value) for name, value in meta.items()}
    return action_from(properties, title, text)


def action_file(file: str, action: Action) -> str:
    """Le fichier de l'action : son titre et ses champs réécrits en place (seuls ceux qui ont changé), son texte réécrit seulement
    s'il a changé (description, listes à cocher, commentaires : voir card_body)."""
    before = read_action(file) if file else None
    unchanged = before and (before.description, before.checklists, before.comments) == (action.description, action.checklists, action.comments)
    body = None if unchanged else card_body(action.description, action.checklists, action.comments)
    return rewritten_page(file, action.title, action_properties(action), OPTIONAL_ACTION_PROPERTIES, body)


def read_project(file: str) -> Project:
    meta, body = split_front_matter(file)
    return Project(split_title(meta, body, "")[0], palette_color(str(meta.get(COLOR_PROPERTY) or "")))


def project_file(file: str, project: Project) -> str:
    """Le fichier d'un projet : son titre et sa couleur réécrits en place, le reste de la page gardé."""
    header, body = split_header(file)
    header = updated_header(header, {TYPE_PROPERTY: PROJECT_TYPE, COLOR_PROPERTY: project.color})
    return with_heading_title(header + body, project.title)


def read_steps(file: str) -> tuple[str, ...]:
    """Les étapes d'un CRM (la propriété « etapes » de sa page, dans l'ordre de ses colonnes) ; celles par défaut tant qu'il
    n'a pas choisi les siennes."""
    meta, _ = split_front_matter(file)
    if STEPS_PROPERTY not in meta:
        return DEFAULT_STEPS
    steps = meta[STEPS_PROPERTY] or []
    if isinstance(steps, str):  # l'écriture d'avant : une chaîne à virgules
        steps = [step for step in steps.split(",") if step.strip()]
    return tuple(str(s).strip() for s in steps)


def steps_file(file: str, steps: tuple[str, ...]) -> str:
    """La page du CRM avec ses étapes dans l'en-tête ; le reste de la page est gardé."""
    file = without_legacy_title(file)
    header, body = split_header(file)
    if STEPS_PROPERTY in split_front_matter(file)[0] and same_value(split_front_matter(file)[0][STEPS_PROPERTY], list(steps)):
        return file
    return with_yaml_property(header, STEPS_PROPERTY, list(steps)) + body  # une liste vide s'écrit aussi : aucune étape


def read_career(file: str) -> Career:
    meta, _ = split_front_matter(file)
    company = str(meta.get(COMPANY_PROPERTY) or "").strip().removeprefix("[[").removesuffix("]]").strip()
    stints = meta.get(CAREER_PROPERTY) or []
    stints = stints if isinstance(stints, list) else [stints]  # un seul passage écrit à la main, sans liste
    company = "" if company == NODATA else company
    return Career(company, tuple(s for s in (stint_from(str(t)) for t in stints if t) if s))


def career_file(file: str, career: Career) -> str:
    header, body = split_header(without_legacy_title(file))
    properties = {COMPANY_PROPERTY: f"[[{career.company}]]" if career.company else "", CAREER_PROPERTY: [stint_text(s) for s in career.stints]}
    return updated_header(header, properties, (COMPANY_PROPERTY, CAREER_PROPERTY)) + body

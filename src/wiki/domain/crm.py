"""CRM : un type de page du wiki, pour une petite équipe. Sous un CRM, un dossier par sorte de fiche : les personnes,
les actions (et bientôt les entreprises), chacune une page à elle. Une action est un échange entre nous et une
personne : IN (elle vient vers nous) ou OUT (nous allons vers elle), avec un statut ; ses champs sont les propriétés de
sa page, sa description son texte (suivi de ses checklists et de ses commentaires ; une page qui reçoit aussi des pièces jointes). Les champs d'une
personne (fonction, e-mail…) sont des propriétés de sa page, ses notes son texte."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, replace
from typing import Any
from datetime import date as calendar

from wiki.domain.days import is_day
from wiki.domain.board_columns import column_names
from wiki.domain.card_body import (
    Checklist,
    Comment,
    clean_block,
    clean_tags,
    rank_from,
    rank_value,
    split_card_body,
    tags_from,
)
from wiki.domain.model import TYPE_PROPERTY, Page, PageId, PageType, page_type

CRM_TYPE = "crm"
FOLDER_TYPE = "crm-dossier"
COMPANY_TYPE = "crm-entreprise"
PROJECT_TYPE = "crm-projet"
PERSON_TYPE = "crm-personne"
ACTION_TYPE = "crm-action"
PAGE_TYPE = PageType(CRM_TYPE, "un CRM")
FOLDER_PAGE_TYPE = PageType(FOLDER_TYPE, "un dossier du CRM")
COMPANY_PAGE_TYPE = PageType(COMPANY_TYPE, "une entreprise du CRM")
# La couleur d'un projet se change dans le CRM : à la main, une couleur hors palette le rendrait illisible.
PROJECT_PAGE_TYPE = PageType(PROJECT_TYPE, "un projet du CRM", {"couleur": "« couleur » se change dans le CRM"})
# L'entreprise et le parcours d'une personne se changent dans le CRM (« Changer d'entreprise »).
PERSON_PAGE_TYPE = PageType(PERSON_TYPE, "une personne du CRM", {
    name: f"« {name} » se change dans le CRM (Changer d'entreprise)" for name in ("entreprise", "parcours")
})
# Les champs d'une action se changent dans le CRM : à la main, une valeur invalide la rendrait illisible.
ACTION_PAGE_TYPE = PageType(ACTION_TYPE, "une action du CRM", {
    name: f"« {name} » se change dans le CRM" for name in ("personnes", "statut", "date", "canal", "projet", "couleur", "tags", "notes")
})
# Les dossiers d'un CRM : (nom de la page, titre).
COMPANIES_FOLDER = ("entreprises", "Entreprises")
PROJECTS_FOLDER = ("projets", "Projets")
PEOPLE_FOLDER = ("personnes", "Personnes")
ACTIONS_FOLDER = ("actions", "Actions")
# Les noms des dossiers de fiches d'un CRM. Un dossier de fiches n'est pas une page : aucun fichier ne le représente (les
# anciens, `crm-dossier`, restent lus).
FICHE_FOLDERS = (COMPANIES_FOLDER[0], PROJECTS_FOLDER[0], PEOPLE_FOLDER[0], ACTIONS_FOLDER[0])


def is_fiche_folder(page_id: PageId) -> bool:
    """Un dossier de fiches d'un CRM : une page sans fichier, rangée sous son CRM (docs/format-crm.md § 2)."""
    return page_id.parent is not None and page_id.segments[-1] in FICHE_FOLDERS


# Les types dont le titre est le premier titre « # » du texte, et non une propriété « title » (format commun).
HEADING_TITLE_TYPES = (CRM_TYPE, COMPANY_TYPE, PROJECT_TYPE, PERSON_TYPE, ACTION_TYPE)
# L'entreprise des personnes qui n'en ont pas : pas une page, l'absence d'entreprise. Elle existe donc toujours, ne
# se renomme pas et ne se supprime pas.
NODATA = "NODATA"
# La propriété d'une personne qui nomme son entreprise (le nom de sa page, en lien), et celle de son parcours.
COMPANY_PROPERTY = "entreprise"
CAREER_PROPERTY = "parcours"
# La propriété d'une action qui nomme son projet (le nom de sa page, en lien), et celle de la couleur d'un projet.
PROJECT_PROPERTY = "projet"
RANK_PROPERTY = "rang"
COLOR_PROPERTY = "couleur"  # celle d'un projet, et celle d'une action (de la même palette)
TAGS_PROPERTY = "tags"  # ceux d'une action : une liste
# Les propriétés qu'une page d'action n'a que si l'action a la valeur (sans projet, rang, sens, couleur ni tag).
CHANNEL_PROPERTY = "canal"
PERSONS_PROPERTY = "personnes"
NOTES_PROPERTY = "notes"  # les notes liées d'une action : des liens `[[titre de la note]]`
_NOTE_LINK = re.compile(r"\[\[([^\]]+)\]\]")
# Écrite par une version plus ancienne, remplacée par « personnes » au prochain enregistrement de l'action. Le sens, l'auteur et
# l'« entreprise » d'une action n'existent plus : le wiki ne les lit ni ne les écrit, et les garde comme toute propriété inconnue.
LEGACY_ACTION_PROPERTIES = ("personne",)
OPTIONAL_ACTION_PROPERTIES = (PROJECT_PROPERTY, RANK_PROPERTY, COLOR_PROPERTY, TAGS_PROPERTY, CHANNEL_PROPERTY,
                              PERSONS_PROPERTY, NOTES_PROPERTY, *LEGACY_ACTION_PROPERTIES)
STEPS_PROPERTY = "etapes"  # sur la page du CRM : ses étapes, dans l'ordre de ses colonnes
# Les 10 couleurs des projets, par leur nom : les teintes sont dans l'interface. Bien distinctes ; plusieurs projets d'un
# CRM peuvent avoir la même.
PROJECT_COLORS = ("rouge", "orange", "jaune", "vert", "turquoise", "bleu", "violet", "rose", "marron", "ardoise")
# Les anciennes couleurs (palette de 20), lues comme la plus proche de la palette actuelle ; le fichier n'est pas réécrit.
LEGACY_COLORS = {
    "corail": "rouge", "ambre": "orange", "citron": "vert", "emeraude": "vert", "menthe": "vert", "cyan": "turquoise",
    "ciel": "bleu", "indigo": "bleu", "pourpre": "violet", "fuchsia": "rose",
}
# Les champs facultatifs d'une personne, dans leur ordre d'affichage : des propriétés de sa page.
PERSON_FIELDS = ("fonction", "email", "telephone", "linkedin")
# Les champs facultatifs d'une entreprise, de même.
COMPANY_FIELDS = ("site", "secteur", "adresse", "telephone")

FIRST_STATUS = "TODO"  # la première colonne : toujours là
CLOSED_STATUSES = ("Done", "Cancel")  # les dernières : toujours là, et les seules qui terminent une action
DEFAULT_STEPS = ("Progress", "WaitingFor")  # les étapes d'un CRM qui n'a pas choisi les siennes
MAX_STEP_LENGTH = 40
CHANNELS = ("appel", "e-mail", "rendez-vous", "courrier", "salon", "réseau social", "autre")



class InvalidAction(ValueError):
    pass


class InvalidSteps(ValueError):
    pass


def statuses_of(steps: tuple[str, ...]) -> tuple[str, ...]:
    """Les statuts d'un CRM, dans l'ordre de ses colonnes : TODO, ses étapes (entre TODO et Done), Done, Cancel."""
    return (FIRST_STATUS, *steps, *CLOSED_STATUSES)


def check_steps(names: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Les étapes d'un CRM, nettoyées (espaces en trop retirés) ; InvalidSteps si l'une est vide, sur plusieurs lignes, trop
    longue, en double (la casse ne compte pas) ou porte le nom d'une colonne fixe (TODO, Done, Cancel)."""
    return column_names(names, InvalidSteps, "une étape", MAX_STEP_LENGTH, (FIRST_STATUS, *CLOSED_STATUSES))


class NotACrm(ValueError):
    pass


class NotAPerson(ValueError):
    pass


class NotAnAction(ValueError):
    pass


class NotACompany(ValueError):
    pass


class InvalidCompanyChange(ValueError):
    pass


class NotAProject(ValueError):
    pass


class InvalidProject(ValueError):
    pass


def _is(page: Page, kind: str) -> bool:
    return page_type(page) == kind


def is_crm(page: Page) -> bool:
    return _is(page, CRM_TYPE)


def is_person(page: Page) -> bool:
    return _is(page, PERSON_TYPE)


def is_action(page: Page) -> bool:
    return _is(page, ACTION_TYPE)


def is_company(page: Page) -> bool:
    return _is(page, COMPANY_TYPE)


def is_project(page: Page) -> bool:
    return _is(page, PROJECT_TYPE)


def project_color_of(page: Page) -> str:
    """La couleur d'un projet ; vide si elle n'est pas de la palette (fichier modifié à la main)."""
    color = next((p.value for p in page.properties if p.name == COLOR_PROPERTY), "").strip()
    return palette_color(color)


def palette_color(name: str) -> str:
    """Une couleur de la palette ; une ancienne couleur donne la plus proche ; vide si elle est inconnue."""
    name = LEGACY_COLORS.get(name, name)
    return name if name in PROJECT_COLORS else ""


def _unlinked(value: str) -> str:
    return value.strip().removeprefix("[[").removesuffix("]]").strip()


def company_of(page: Page) -> str:
    """L'entreprise d'une personne (le nom de sa page) ; NODATA si elle n'en a pas."""
    return _unlinked(next((p.value for p in page.properties if p.name == COMPANY_PROPERTY), "")) or NODATA


def is_open(status: str) -> bool:
    """Tout est en cours (TODO et les étapes du CRM) sauf Done et Cancel, qui terminent l'action."""
    return status not in CLOSED_STATUSES


def initial_status(chosen: str | None = None) -> str:
    """Le statut d'une action à sa création : celui de la colonne où on l'ajoute, TODO sinon."""
    return chosen or FIRST_STATUS


@dataclass(frozen=True)
class ActionPerson:
    """Une personne d'une action, avec son entreprise du moment : celle qu'elle avait quand on l'a donnée à l'action (le nom
    de sa page ; vide : NODATA). Elle ne change pas quand la personne change d'entreprise."""

    person: str  # le nom de sa page, dans le dossier des personnes
    company: str = ""


_PERSON_ENTRY = re.compile(r"^\[\[([^\]]+)\]\](?:[ \t]*·[ \t]*\[\[([^\]]+)\]\])?$")


def person_entry(person: ActionPerson) -> str:
    """L'écriture d'une personne d'une action : « [[personne]] · [[entreprise]] », sans « · … » dans NODATA."""
    return f"[[{person.person}]]" + (f" · [[{person.company}]]" if person.company else "")


def person_from(text: str) -> ActionPerson | None:
    match = _PERSON_ENTRY.match(text.strip())
    return ActionPerson(match[1].strip(), (match[2] or "").strip()) if match else None


@dataclass(frozen=True)
class Action:
    status: str
    date: str  # « AAAA-MM-JJ » : à faire pour une action en cours, faite pour une action terminée
    title: str
    channel: str = ""
    description: str = ""
    persons: tuple[ActionPerson, ...] = ()  # zéro, une ou plusieurs personnes, chacune avec son entreprise du moment
    project: str = ""  # le nom de la page de son projet, dans le dossier des projets ; vide : sans projet
    checklists: tuple[Checklist, ...] = ()  # écrites après la description
    comments: tuple[Comment, ...] = ()  # écrits après les checklists, signés et datés par le wiki
    rank: int | None = None  # sa place choisie à la main dans la colonne de son statut ; None : classée par date
    color: str = ""  # une couleur de la palette des projets ; vide : sans couleur
    tags: tuple[str, ...] = ()  # des mots courts ; sans doublon (la casse ne compte pas)
    notes: tuple[str, ...] = ()  # les titres des notes liées (pages ordinaires du workspace) ; sans doublon (la casse ne compte pas)

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", clean_tags(tuple(self.tags), InvalidAction))
        if self.color and self.color not in PROJECT_COLORS:
            raise InvalidAction(f"couleur inconnue : {self.color} (au choix : {', '.join(PROJECT_COLORS)}, ou rien)")
        status = " ".join(self.status.split())
        if not status or "\n" in self.status:
            raise InvalidAction("une action doit avoir un statut, sur une ligne")
        object.__setattr__(self, "status", status)  # que ce statut soit une étape du CRM, c'est le cas d'usage qui le vérifie
        if not is_day(self.date):
            raise InvalidAction(f"date invalide : {self.date} (au format 2026-10-26)")
        title = " ".join(self.title.split())
        if not title:
            raise InvalidAction("une action doit avoir un titre")
        if self.channel and self.channel not in CHANNELS:
            raise InvalidAction(f"canal inconnu : {self.channel} (au choix : {', '.join(CHANNELS)})")
        object.__setattr__(self, "title", title)
        object.__setattr__(self, "description", clean_block(self.description))
        object.__setattr__(self, "project", " ".join(self.project.split()))
        object.__setattr__(self, "persons", _clean_persons(self.persons))
        object.__setattr__(self, "notes", _clean_notes(self.notes))


def _clean_persons(persons: tuple[ActionPerson, ...]) -> tuple[ActionPerson, ...]:
    """Les personnes sans doublon (la première écriture reste) ; InvalidAction si l'une n'a pas de nom."""
    kept: dict[str, ActionPerson] = {}
    for p in persons:
        name = " ".join(p.person.split())
        if not name:
            raise InvalidAction("une personne d'une action doit avoir un nom")
        kept.setdefault(name, ActionPerson(name, " ".join(p.company.split())))
    return tuple(kept.values())


def has_person(action: Action, person: str) -> bool:
    """La personne (le nom de sa page) est l'une des personnes de l'action."""
    return any(p.person == person for p in action.persons)


def _clean_notes(notes: tuple[str, ...]) -> tuple[str, ...]:
    """Les titres des notes liées, sur une ligne, sans doublon (la casse ne compte pas) ni titre vide."""
    kept: dict[str, str] = {}
    for note in notes:
        title = " ".join(note.split())
        if title:
            kept.setdefault(title.casefold(), title)
    return tuple(kept.values())


def late_days(action: Action, today: str) -> int:
    """De combien de jours la date d'une action en cours est passée ; 0 le jour même, avant, et pour une action terminée
    ou annulée (jamais en retard)."""
    if not is_open(action.status):
        return 0
    return max(0, (calendar.fromisoformat(today) - calendar.fromisoformat(action.date)).days)


def is_due_today(action: Action, today: str) -> bool:
    """Une action en cours datée du jour : pas encore en retard, mais c'est le dernier jour."""
    return is_open(action.status) and action.date == today


# Les champs d'une action dans les propriétés de sa page, dans leur ordre : la propriété → le champ.
_FIELDS = {"statut": "status", "date": "date", CHANNEL_PROPERTY: "channel", PROJECT_PROPERTY: "project", COLOR_PROPERTY: "color"}


def action_properties(action: Action) -> dict[str, str | list[str]]:
    """Les propriétés de la page d'une action (son type d'abord ; sa personne en lien, comme dans Obsidian ; ses tags en liste)."""
    values: dict = {PERSONS_PROPERTY: [person_entry(p) for p in action.persons]}
    values |= {name: getattr(action, field) for name, field in _FIELDS.items()}
    values[NOTES_PROPERTY] = [f"[[{title}]]" for title in action.notes]
    if action.project:  # sans projet, la page n'a pas la propriété
        values[PROJECT_PROPERTY] = f"[[{action.project}]]"
    else:
        del values[PROJECT_PROPERTY]
    values[TAGS_PROPERTY] = list(action.tags)
    for name in (PERSONS_PROPERTY, COLOR_PROPERTY, TAGS_PROPERTY, CHANNEL_PROPERTY, NOTES_PROPERTY):  # sans sens, couleur, tag ni canal : pas de propriété
        if not values[name]:
            del values[name]
    if action.rank is not None:  # sans rang, la page n'a pas la propriété
        values[RANK_PROPERTY] = rank_value(action.rank)
    return {TYPE_PROPERTY: ACTION_TYPE, **values}


def action_from(properties: dict[str, Any], title: str, description: str) -> Action:
    """L'action d'après les propriétés de sa page (des textes, ou des listes pour les tags) ; InvalidAction si elles ne forment
    pas une action."""
    fields: dict = {field: properties.get(name, "") for name, field in _FIELDS.items()}
    fields["tags"] = tags_from(properties.get(TAGS_PROPERTY))
    fields["persons"] = _persons_from(properties)
    fields["notes"] = tuple(_NOTE_LINK.findall(str(properties.get(NOTES_PROPERTY) or "") if not isinstance(properties.get(NOTES_PROPERTY), list) else " ".join(properties[NOTES_PROPERTY])))
    fields["project"] = _unlinked(fields["project"])
    fields["color"] = palette_color(fields["color"].strip())  # une couleur écrite à la main hors palette : sans couleur
    description, checklists, comments = split_card_body(description)
    return Action(**fields, title=title, description=description, checklists=checklists, comments=comments,
                  rank=rank_from(properties.get(RANK_PROPERTY, "")))


def _persons_from(properties: dict[str, Any]) -> tuple[ActionPerson, ...]:
    """Les personnes de l'action : la liste « personnes » (ou le texte que la page en montre) ; à défaut, la « personne » et
    l'« entreprise » de l'action, écrites par une version plus ancienne."""
    raw = properties.get(PERSONS_PROPERTY)
    entries = raw if isinstance(raw, (list, tuple)) else str(raw or "").split(",")
    persons = tuple(p for entry in entries if (p := person_from(str(entry))))
    if persons or not (legacy := _unlinked(str(properties.get("personne") or ""))):
        return persons
    company = _unlinked(str(properties.get("entreprise") or ""))
    return (ActionPerson(legacy, "" if company in ("", NODATA) else company),)


def action_of(page: Page) -> Action:
    return action_from({p.name: p.value for p in page.properties}, page.title, page.markdown)


@dataclass(frozen=True)
class Project:
    """Un projet du CRM : un nom et une couleur de la palette. Son nom d'origine (celui de sa page) ne change jamais :
    c'est lui que ses actions nomment ; le titre se change."""

    title: str
    color: str

    def __post_init__(self) -> None:
        title = " ".join(self.title.split())
        if not title:
            raise InvalidProject("un projet doit avoir un nom")
        if self.color not in PROJECT_COLORS:
            raise InvalidProject(f"couleur inconnue : {self.color} (au choix : {', '.join(PROJECT_COLORS)})")
        object.__setattr__(self, "title", title)


def next_color(used) -> str:
    """La couleur d'un nouveau projet : la moins utilisée de la palette, la première en cas d'égalité."""
    counts = Counter(used)
    return min(PROJECT_COLORS, key=lambda color: counts[color])


def ordered(actions) -> tuple:
    """Les actions en cours d'abord, puis les terminées ; dans chaque groupe, de la plus récente à la plus ancienne.
    actions : des Action, ou des objets qui en ont une (attribut action)."""
    def key(item):
        a = getattr(item, "action", item)
        return (not is_open(a.status), -calendar.fromisoformat(a.date).toordinal())

    return tuple(sorted(actions, key=key))


def updated(before: Action, after: Action) -> Action:
    """L'action modifiée : ses personnes restent celles d'origine ; son rang aussi, sauf si son
    statut change (elle change de colonne : sa place choisie dans l'ancienne ne vaut plus)."""
    rank = before.rank if after.status == before.status else None
    return replace(after, persons=before.persons, rank=rank)


# --- L'entreprise d'une personne et son parcours ---


@dataclass(frozen=True)
class Stint:
    """Un passage dans une entreprise (le nom de sa page), du … au … (fin vide : elle y est encore)."""

    company: str
    start: str
    end: str = ""


@dataclass(frozen=True)
class Career:
    """L'entreprise d'une personne (le nom de sa page ; vide : NODATA) et son parcours, du plus ancien au plus récent."""

    company: str = ""
    stints: tuple[Stint, ...] = ()


_STINT = re.compile(r"^\[\[([^\]]+)\]\][ \t]*·[ \t]*(\d{4}-\d{2}-\d{2})[ \t]*→[ \t]*(\d{4}-\d{2}-\d{2})?[ \t]*$")


def stint_text(stint: Stint) -> str:
    return f"[[{stint.company}]] · {stint.start} → {stint.end}".rstrip()


def stint_from(text: str) -> Stint | None:
    match = _STINT.match(text.strip())
    return Stint(match[1].strip(), match[2], match[3] or "") if match else None


def change_company(career: Career, company: str, day: str) -> Career:
    """La personne rejoint company (vide : NODATA) le jour day : son passage en cours se ferme ce jour-là."""
    if not is_day(day):
        raise InvalidCompanyChange(f"date invalide : {day} (au format 2026-10-26)")
    if company == career.company:
        raise InvalidCompanyChange("la personne est déjà dans cette entreprise")
    stints = list(career.stints)
    if stints and not stints[-1].end and stints[-1].company == career.company:
        if day < stints[-1].start:
            raise InvalidCompanyChange(f"la personne est entrée dans son entreprise le {stints[-1].start}")
        stints[-1] = replace(stints[-1], end=day)
    if company:
        stints.append(Stint(company, day))
    return Career(company, tuple(stints))

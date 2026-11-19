"""CRM : un type de page du wiki, pour une petite équipe. Sous un CRM, un dossier par sorte de fiche : les personnes,
les actions (et bientôt les entreprises), chacune une page à elle. Une action est un échange entre nous et une
personne : IN (elle vient vers nous) ou OUT (nous allons vers elle), avec un statut ; ses champs sont les propriétés de
sa page, sa description son texte (suivi de ses checklists et de ses commentaires ; une page qui reçoit aussi des pièces jointes). Les champs d'une
personne (fonction, e-mail…) sont des propriétés de sa page, ses notes son texte."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date as calendar

from wiki.domain.days import is_day
from wiki.domain.kanban import (
    Checklist,
    Comment,
    checklist_markdown,
    clean_tags,
    comments_markdown,
    forbid_foreign_removals,
    sign_comment,
    split_card_text,
)
from wiki.domain.model import TYPE_PROPERTY, Page, PageType, page_type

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
    name: f"« {name} » se change dans le CRM" for name in ("personne", "sens", "statut", "date", "canal", "auteur", "entreprise", "projet", "couleur", "tags")
})
# Les dossiers d'un CRM : (nom de la page, titre).
COMPANIES_FOLDER = ("entreprises", "Entreprises")
PROJECTS_FOLDER = ("projets", "Projets")
PEOPLE_FOLDER = ("personnes", "Personnes")
ACTIONS_FOLDER = ("actions", "Actions")
# L'entreprise des personnes qui n'en ont pas : pas une page, l'absence d'entreprise. Elle existe donc toujours, ne
# se renomme pas et ne se supprime pas.
NODATA = "NODATA"
# La propriété d'une personne qui nomme son entreprise (le nom de sa page, en lien), et celle de son parcours.
COMPANY_PROPERTY = "entreprise"
CAREER_PROPERTY = "parcours"
# La propriété d'une action qui nomme son projet (le nom de sa page, en lien), et celle de la couleur d'un projet.
PROJECT_PROPERTY = "projet"
RANK_PROPERTY = "rang"
DIRECTION_PROPERTY = "sens"
COLOR_PROPERTY = "couleur"  # celle d'un projet, et celle d'une action (de la même palette)
TAGS_PROPERTY = "tags"  # ceux d'une action, séparés par des virgules
# Les propriétés qu'une page d'action n'a que si l'action a la valeur (sans projet, rang, sens, couleur ni tag).
OPTIONAL_ACTION_PROPERTIES = (PROJECT_PROPERTY, RANK_PROPERTY, DIRECTION_PROPERTY, COLOR_PROPERTY, TAGS_PROPERTY)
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

DIRECTIONS = ("IN", "OUT")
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
    fixed = {name.casefold() for name in (FIRST_STATUS, *CLOSED_STATUSES)}
    steps: list[str] = []
    for raw in names:
        step = " ".join(raw.split())
        if not step or "\n" in raw or "\r" in raw:
            raise InvalidSteps("une étape tient sur une ligne et n'est pas vide")
        if len(step) > MAX_STEP_LENGTH:
            raise InvalidSteps(f"« {step[:20]}… » est trop longue (au plus {MAX_STEP_LENGTH} caractères)")
        if step.casefold() in fixed:
            raise InvalidSteps(f"« {step} » est une colonne fixe ({FIRST_STATUS}, {', '.join(CLOSED_STATUSES)})")
        if any(step.casefold() == other.casefold() for other in steps):
            raise InvalidSteps(f"« {step} » est en double")
        steps.append(step)
    return tuple(steps)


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


def initial_status(direction: str, chosen: str | None = None) -> str:
    """Une action IN naît en TODO ; une action OUT au statut choisi, Done par défaut (un appel déjà passé) ; une action
    sans sens au statut choisi, TODO par défaut."""
    if direction == "IN":
        return FIRST_STATUS
    return chosen or ("Done" if direction == "OUT" else FIRST_STATUS)


def _block(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n")).strip("\n")


@dataclass(frozen=True)
class Action:
    direction: str  # IN, OUT, ou vide : sans sens
    status: str
    date: str  # « AAAA-MM-JJ » : à faire pour une action en cours, faite pour une action terminée
    title: str
    channel: str = ""
    description: str = ""
    author: str = ""  # qui l'a saisie : fixé par le wiki
    company: str = ""  # l'entreprise de la personne au moment de l'action : fixée par le wiki
    person: str = ""  # le nom de la page de sa personne, dans le dossier des personnes
    project: str = ""  # le nom de la page de son projet, dans le dossier des projets ; vide : sans projet
    checklists: tuple[Checklist, ...] = ()  # écrites après la description, comme celles d'une carte de Kanban
    comments: tuple[Comment, ...] = ()  # écrits après les checklists, signés et datés par le wiki
    rank: int | None = None  # sa place choisie à la main dans la colonne de son statut ; None : classée par date
    color: str = ""  # une couleur de la palette des projets ; vide : sans couleur
    tags: tuple[str, ...] = ()  # des mots courts, comme ceux d'une carte de Kanban ; sans doublon (la casse ne compte pas)

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", clean_tags(tuple(self.tags), InvalidAction))
        if self.color and self.color not in PROJECT_COLORS:
            raise InvalidAction(f"couleur inconnue : {self.color} (au choix : {', '.join(PROJECT_COLORS)}, ou rien)")
        if self.direction and self.direction not in DIRECTIONS:
            raise InvalidAction(f"sens inconnu : {self.direction} (IN, OUT, ou rien)")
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
        object.__setattr__(self, "description", _block(self.description))
        for name in ("author", "company", "person", "project"):
            object.__setattr__(self, name, " ".join(getattr(self, name).split()))


def late_days(action: Action, today: str) -> int:
    """De combien de jours la date d'une action en cours est passée ; 0 le jour même, avant, et pour une action terminée
    ou annulée (jamais en retard)."""
    if not is_open(action.status):
        return 0
    return max(0, (calendar.fromisoformat(today) - calendar.fromisoformat(action.date)).days)


def action_changes(before: Action, after: Action) -> list[tuple[str, str, str]]:
    """Ce qui change d'une version de l'action à la suivante, pour son historique : le statut et la date seulement,
    chacun (champ, avant, après)."""
    return [(field, getattr(before, field), getattr(after, field)) for field in ("status", "date")
            if getattr(before, field) != getattr(after, field)]


def is_due_today(action: Action, today: str) -> bool:
    """Une action en cours datée du jour : pas encore en retard, mais c'est le dernier jour."""
    return is_open(action.status) and action.date == today


# Les champs d'une action dans les propriétés de sa page, dans leur ordre : la propriété → le champ.
_FIELDS = {"personne": "person", DIRECTION_PROPERTY: "direction", "statut": "status", "date": "date", "canal": "channel",
           "auteur": "author", "entreprise": "company", PROJECT_PROPERTY: "project", COLOR_PROPERTY: "color"}


def action_properties(action: Action) -> dict[str, str]:
    """Les propriétés de la page d'une action (son type d'abord ; sa personne en lien, comme dans Obsidian)."""
    values = {name: getattr(action, field) for name, field in _FIELDS.items()}
    values["personne"] = f"[[{action.person}]]" if action.person else ""
    if action.project:  # sans projet, la page n'a pas la propriété
        values[PROJECT_PROPERTY] = f"[[{action.project}]]"
    else:
        del values[PROJECT_PROPERTY]
    values[TAGS_PROPERTY] = ", ".join(action.tags)
    for name in (DIRECTION_PROPERTY, COLOR_PROPERTY, TAGS_PROPERTY):  # sans sens, couleur ni tag : la page n'a pas la propriété
        if not values[name]:
            del values[name]
    if action.rank is not None:  # sans rang, la page n'a pas la propriété
        values[RANK_PROPERTY] = str(action.rank)
    return {TYPE_PROPERTY: ACTION_TYPE, **values}


def split_body(body: str) -> tuple[str, tuple[Checklist, ...], tuple[Comment, ...]]:
    """Le texte d'une action : sa description, ses checklists et ses commentaires (comme une carte de Kanban)."""
    description, checklists, comments = split_card_text(body.split("\n"))
    return description.rstrip(), checklists, comments


def body_of(action: Action) -> str:
    """Le texte de la page d'une action : sa description, puis ses checklists, puis ses commentaires."""
    lists = [checklist_markdown(c) for c in action.checklists]
    return "\n\n".join(part for part in (action.description, *lists, comments_markdown(action.comments)) if part)


def action_from(properties: dict[str, str], title: str, description: str) -> Action:
    """L'action d'après les propriétés de sa page ; InvalidAction si elles ne forment pas une action."""
    fields: dict = {field: properties.get(name, "") for name, field in _FIELDS.items()}
    fields["tags"] = tuple(tag for tag in properties.get(TAGS_PROPERTY, "").split(",") if tag.strip())
    fields["person"] = _unlinked(fields["person"])
    fields["project"] = _unlinked(fields["project"])
    fields["color"] = palette_color(fields["color"].strip())  # une couleur écrite à la main hors palette : sans couleur
    description, checklists, comments = split_body(description)
    rank = properties.get(RANK_PROPERTY, "")
    return Action(**fields, title=title, description=description, checklists=checklists, comments=comments,
                  rank=int(rank) if rank.isdigit() else None)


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


def sign_action_comments(before: tuple[Comment, ...], after: tuple[Comment, ...], author: str, now: str) -> tuple[Comment, ...]:
    """Les commentaires à enregistrer : ceux déjà là restent tels quels ; un nouveau est signé author et daté now, quoi
    qu'en dise qui enregistre ; l'auteur modifie (sa date reste) ou supprime les siens. ForeignComment si celui de
    quelqu'un d'autre change ou disparaît."""
    stored = [(comment, "") for comment in before]
    signed = tuple(sign_comment(stored, comment, author, now) for comment in after)
    forbid_foreign_removals(stored, author)
    return signed


def updated(before: Action, after: Action) -> Action:
    """L'action modifiée : son auteur, son entreprise et sa personne restent ceux d'origine ; son rang aussi, sauf si son
    statut change (elle change de colonne : sa place choisie dans l'ancienne ne vaut plus)."""
    rank = before.rank if after.status == before.status else None
    return replace(after, author=before.author, company=before.company, person=before.person, rank=rank)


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

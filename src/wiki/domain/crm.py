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

from wiki.domain.kanban import Checklist, ChecklistItem, Comment, ForeignComment
from wiki.domain.model import TYPE_PROPERTY, Page, PageType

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
    name: f"« {name} » se change dans le CRM" for name in ("personne", "sens", "statut", "date", "canal", "auteur", "entreprise", "projet")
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
COLOR_PROPERTY = "couleur"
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
STATUSES = ("TODO", "Progress", "WaitingFor", "Done", "Cancel")
OPEN_STATUSES = ("TODO", "Progress", "WaitingFor")
CHANNELS = ("appel", "e-mail", "rendez-vous", "courrier", "salon", "réseau social", "autre")

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class InvalidAction(ValueError):
    pass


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
    return any(p.name == TYPE_PROPERTY and p.value == kind for p in page.properties)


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
    """TODO, Progress et WaitingFor sont en cours ; Done et Cancel, terminées."""
    return status in OPEN_STATUSES


def initial_status(direction: str, chosen: str | None = None) -> str:
    """Une action IN naît en TODO ; une action OUT au statut choisi, Done par défaut (un appel déjà passé)."""
    if direction == "IN":
        return "TODO"
    return chosen or "Done"


def _block(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip("\n").split("\n")).strip("\n")


@dataclass(frozen=True)
class Action:
    direction: str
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

    def __post_init__(self) -> None:
        if self.direction not in DIRECTIONS:
            raise InvalidAction(f"sens inconnu : {self.direction} (IN ou OUT)")
        if self.status not in STATUSES:
            raise InvalidAction(f"statut inconnu : {self.status} (au choix : {', '.join(STATUSES)})")
        if not _DATE.match(self.date) or not _is_day(self.date):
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


def _is_day(text: str) -> bool:
    try:
        calendar.fromisoformat(text)
    except ValueError:
        return False
    return True


# Les champs d'une action dans les propriétés de sa page, dans leur ordre : la propriété → le champ.
_FIELDS = {"personne": "person", "sens": "direction", "statut": "status", "date": "date", "canal": "channel",
           "auteur": "author", "entreprise": "company", PROJECT_PROPERTY: "project"}


def action_properties(action: Action) -> dict[str, str]:
    """Les propriétés de la page d'une action (son type d'abord ; sa personne en lien, comme dans Obsidian)."""
    values = {name: getattr(action, field) for name, field in _FIELDS.items()}
    values["personne"] = f"[[{action.person}]]" if action.person else ""
    if action.project:  # sans projet, la page n'a pas la propriété
        values[PROJECT_PROPERTY] = f"[[{action.project}]]"
    else:
        del values[PROJECT_PROPERTY]
    return {TYPE_PROPERTY: ACTION_TYPE, **values}


_CHECKLIST_HEAD = re.compile(r"^####[ \t]+Checklist[ \t]*:[ \t]*(.+?)[ \t]*$", re.IGNORECASE)
_CHECKLIST_ITEM = re.compile(r"^[-*][ \t]+\[([ xX])\][ \t]+(.+?)[ \t]*$")
_COMMENTS_HEAD = re.compile(r"^####[ \t]+Commentaires[ \t]*$", re.IGNORECASE)
_COMMENT = re.compile(r"^[-*+][ \t]+\*\*(.+?)\*\*[ \t]*·[ \t]*([^·]+?)[ \t]*·[ \t]?(.*)$")
_INDENT = "  "


def _comments(lines: list[str]) -> tuple[Comment, ...]:
    """Les commentaires : « - **auteur** · date · texte », les lignes suivantes d'un commentaire en retrait."""
    found: list[list] = []
    for line in lines:
        if match := _COMMENT.match(line):
            found.append([match[1], match[2], [match[3]]])
        elif line.startswith(_INDENT) and found:
            found[-1][2].append(line[len(_INDENT):])
    return tuple(Comment(author, date, "\n".join(text)) for author, date, text in found if "".join(text).strip())


def split_body(body: str) -> tuple[str, tuple[Checklist, ...], tuple[Comment, ...]]:
    """Le texte d'une action : sa description, puis ses checklists (« #### Checklist : nom » et ses cases), puis ses
    commentaires (« #### Commentaires »)."""
    lines = body.split("\n")
    comments_at = next((i for i, line in enumerate(lines) if _COMMENTS_HEAD.match(line)), len(lines))
    comments = _comments(lines[comments_at + 1:])
    lines = lines[:comments_at]
    heads = [i for i, line in enumerate(lines) if _CHECKLIST_HEAD.match(line)]
    if not heads:
        return "\n".join(lines).rstrip(), (), comments
    checklists = []
    for start, end in zip(heads, [*heads[1:], len(lines)], strict=True):
        items = [ChecklistItem(m[2], m[1] != " ") for m in map(_CHECKLIST_ITEM.match, lines[start + 1:end]) if m]
        checklists.append(Checklist(_CHECKLIST_HEAD.match(lines[start])[1], tuple(items)))
    return "\n".join(lines[:heads[0]]).rstrip(), tuple(checklists), comments


def _comments_text(comments: tuple[Comment, ...]) -> str:
    lines = []
    for comment in comments:
        first, *rest = comment.text.split("\n")
        lines.append(f"- **{comment.author}** · {comment.date} · {first}")
        lines.extend(f"{_INDENT}{line}" if line else _INDENT.rstrip() for line in rest)
    return "#### Commentaires\n" + "\n".join(lines) if comments else ""


def body_of(action: Action) -> str:
    """Le texte de la page d'une action : sa description, puis ses checklists, puis ses commentaires."""
    lists = [f"#### Checklist : {c.name}" + "".join(f"\n- [{'x' if i.done else ' '}] {i.text}" for i in c.items) for c in action.checklists]
    return "\n\n".join(part for part in (action.description, *lists, _comments_text(action.comments)) if part)


def action_from(properties: dict[str, str], title: str, description: str) -> Action:
    """L'action d'après les propriétés de sa page ; InvalidAction si elles ne forment pas une action."""
    fields = {field: properties.get(name, "") for name, field in _FIELDS.items()}
    fields["person"] = _unlinked(fields["person"])
    fields["project"] = _unlinked(fields["project"])
    description, checklists, comments = split_body(description)
    return Action(**fields, title=title, description=description, checklists=checklists, comments=comments)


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
    remaining = list(before)

    def take(match) -> Comment | None:
        found = next((kept for kept in remaining if match(kept)), None)
        if found is not None:
            remaining.remove(found)
        return found

    def signed(comment: Comment) -> Comment:
        if take(lambda kept: kept == comment):
            return comment
        stored = take(lambda kept: (kept.author, kept.date) == (comment.author, comment.date))
        if stored is None:
            return Comment(author, now, comment.text)
        if stored.author != author:
            raise ForeignComment(f"le commentaire de {stored.author} ne se modifie pas")
        return Comment(author, stored.date, comment.text)

    result = tuple(signed(comment) for comment in after)
    for comment in remaining:
        if comment.author != author:
            raise ForeignComment(f"le commentaire de {comment.author} ne se supprime pas")
    return result


def updated(before: Action, after: Action) -> Action:
    """L'action modifiée : son auteur, son entreprise et sa personne restent ceux d'origine."""
    return replace(after, author=before.author, company=before.company, person=before.person)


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
    if not _DATE.match(day) or not _is_day(day):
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

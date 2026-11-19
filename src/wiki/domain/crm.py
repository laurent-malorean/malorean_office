"""CRM : un type de page du wiki, pour une petite équipe. Sous un CRM, des personnes (un autre type de page) ; chaque
personne a des notes et des actions, des échanges entre nous et elle : IN (elle vient vers nous) ou OUT (nous allons
vers elle), chacune avec un statut. Les champs d'une personne (fonction, e-mail…) sont des propriétés de sa page."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date as calendar

from wiki.domain.model import TYPE_PROPERTY, Page, PageType

CRM_TYPE = "crm"
PERSON_TYPE = "crm-personne"
PAGE_TYPE = PageType(CRM_TYPE, "un CRM")
PERSON_PAGE_TYPE = PageType(PERSON_TYPE, "une personne du CRM")
# L'entreprise des personnes qui n'en ont pas.
NODATA = "NODATA"
# La propriété d'une personne qui nomme son entreprise.
COMPANY_PROPERTY = "entreprise"
# Les champs facultatifs d'une personne, dans leur ordre d'affichage : des propriétés de sa page.
PERSON_FIELDS = ("fonction", "email", "telephone", "linkedin")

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


def is_crm(page: Page) -> bool:
    return any(p.name == TYPE_PROPERTY and p.value == CRM_TYPE for p in page.properties)


def is_person(page: Page) -> bool:
    return any(p.name == TYPE_PROPERTY and p.value == PERSON_TYPE for p in page.properties)


def company_of(page: Page) -> str:
    """L'entreprise d'une personne ; NODATA si elle n'en a pas."""
    value = next((p.value for p in page.properties if p.name == COMPANY_PROPERTY), "")
    return value.removeprefix("[[").removesuffix("]]").strip() or NODATA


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
        object.__setattr__(self, "author", " ".join(self.author.split()))
        object.__setattr__(self, "company", " ".join(self.company.split()))


def _is_day(text: str) -> bool:
    try:
        calendar.fromisoformat(text)
    except ValueError:
        return False
    return True


@dataclass(frozen=True)
class Person:
    """Le contenu de la page d'une personne : ses notes (Markdown) et ses actions, dans l'ordre d'affichage."""

    notes: str = ""
    actions: tuple[Action, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "notes", _block(self.notes))


def ordered(actions: tuple[Action, ...] | list[Action]) -> tuple[Action, ...]:
    """Les actions en cours d'abord, puis les terminées ; dans chaque groupe, de la plus récente à la plus ancienne."""
    return tuple(sorted(actions, key=lambda a: (not is_open(a.status), _days_before(a.date))))


def _days_before(day: str) -> int:
    return -calendar.fromisoformat(day).toordinal()


def add_action(person: Person, action: Action) -> Person:
    return replace(person, actions=ordered((*person.actions, action)))


def update_action(person: Person, index: int, action: Action) -> Person:
    """L'action à cette place, modifiée : son auteur et son entreprise restent ceux d'origine."""
    before = _at(person, index)
    changed = replace(action, author=before.author, company=before.company)
    return replace(person, actions=ordered((*person.actions[:index], changed, *person.actions[index + 1:])))


def delete_action(person: Person, index: int) -> Person:
    _at(person, index)
    return replace(person, actions=person.actions[:index] + person.actions[index + 1:])


def _at(person: Person, index: int) -> Action:
    if not 0 <= index < len(person.actions):
        raise InvalidAction("cette action n'existe plus")
    return person.actions[index]

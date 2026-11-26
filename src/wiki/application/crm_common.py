"""Ce que les cas d'usage du CRM ont en commun : où est chaque fiche, les dossiers du CRM, la lecture de ses pages."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from wiki.application.card_pages import card_entries, checked_page
from wiki.application.ports import WorkspaceRepository
from wiki.domain.crm import (
    ACTIONS_FOLDER,
    COMPANIES_FOLDER,
    PEOPLE_FOLDER,
    CRM_TYPE,
    NODATA,
    PROJECTS_FOLDER,
    Action,
    ActionPerson,
    InvalidAction,
    NotACompany,
    NotACrm,
    NotAnAction,
    NotAPerson,
    NotAProject,
    action_of,
    company_of,
    is_action,
    is_company,
    is_crm,
    is_person,
    is_project,
    project_color_of,
    statuses_of,
    TAGS_PROPERTY,
)
from wiki.domain.search import normalize
from wiki.domain.card_body import tags_from
from wiki.domain.model import (
    InvalidProperty,
    Page,
    PageId,
    PageSummary,
)



@dataclass(frozen=True)
class ActionPersonLine:
    """Une personne d'une action pour l'affichage : sa fiche, et son entreprise du moment (celle qu'elle avait quand on l'a
    donnée à l'action : sa fiche si elle est encore dans le CRM, NODATA sans entreprise)."""

    page: PageSummary
    company_id: PageId | None
    company: str  # son titre ; le nom de sa page si elle n'est plus dans le CRM


@dataclass(frozen=True)
class ActionNoteLine:
    """Une note liée d'une action : son titre, et sa page si une note du workspace porte ce titre (la casse et les accents ne comptent
    pas) ; sans page, la note liée reste liée (comme un lien vers une note absente)."""

    title: str
    page: PageId | None


@dataclass(frozen=True)
class ActionEntry:
    """Une action avec de quoi la modifier : sa page et sa version ; ses personnes encore dans le CRM (une personne supprimée
    n'est plus montrée)."""

    id: PageId
    version: str
    action: Action
    persons: tuple[ActionPersonLine, ...] = ()
    notes: tuple[ActionNoteLine, ...] = ()


@dataclass(frozen=True)
class ProjectLine:
    """Un projet du CRM dans sa liste : sa page, sa couleur (vide si le fichier a été modifié à la main) et sa version,
    pour le modifier."""

    page: PageSummary
    color: str
    version: str = ""
    tags: tuple[str, ...] = ()


def crm_of(page_id: PageId) -> PageId:
    """Le CRM d'une fiche : la page au-dessus de son dossier."""
    return page_id.parent.parent


def clean_fields(fields: Mapping[str, str], allowed: tuple[str, ...]) -> dict[str, str]:
    unknown = set(fields) - set(allowed)
    if unknown:
        raise InvalidProperty(f"champ inconnu : {', '.join(sorted(unknown))}")
    return {name: " ".join(value.split()) for name, value in fields.items() if value.strip()}


def titles_of(companies: list[Page]) -> dict[str, str]:
    return {c.id.segments[-1]: c.title for c in companies}


def company_ref(crm_id: PageId, name: str, titles: Mapping[str, str], missing: str = NODATA) -> tuple[PageId | None, str]:
    """(la page, le titre) d'une entreprise d'après le nom de sa page ; (None, missing) si elle n'est pas (plus) là."""
    if name in titles:
        return crm_id.child(COMPANIES_FOLDER[0]).child(name), titles[name]
    return None, missing


def company_in(repository: WorkspaceRepository, workspace: str, crm_id: PageId, company_id: PageId) -> None:
    """Une entreprise de ce CRM, sinon NotACompany."""
    if company_id.parent != crm_id.child(COMPANIES_FOLDER[0]) or not repository.page_exists(workspace, company_id):
        raise NotACompany(f"« {company_id.segments[-1]} » n'est pas une entreprise de ce CRM")
    company_page(repository, workspace, company_id)


def project_pages(repository: WorkspaceRepository, workspace: str, crm_id: PageId) -> list[Page]:
    return pages_of(repository, workspace, crm_id, PROJECTS_FOLDER, is_project)


def project_lines(repository: WorkspaceRepository, workspace: str, crm_id: PageId) -> tuple[ProjectLine, ...]:
    """Les projets du CRM, avec leur couleur et leur version : pour les choisir, ou les modifier."""
    return tuple(ProjectLine(p.summary, project_color_of(p), p.version, tags_of(p)) for p in project_pages(repository, workspace, crm_id))


def project_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    return checked_page(repository, workspace, page_id, is_project, NotAProject, "un projet d'un CRM")


def project_in(repository: WorkspaceRepository, workspace: str, crm_id: PageId, project_id: PageId) -> None:
    """Un projet de ce CRM, sinon NotAProject."""
    if project_id.parent != crm_id.child(PROJECTS_FOLDER[0]) or not repository.page_exists(workspace, project_id):
        raise NotAProject(f"« {project_id.segments[-1]} » n'est pas un projet de ce CRM")
    project_page(repository, workspace, project_id)


def folder_of(crm_id: PageId, folder: tuple[str, str]) -> PageId:
    """Le dossier de fiches du CRM : il n'a pas de page, il naît avec sa première fiche."""
    return crm_id.child(folder[0])


def pages_of(repository: WorkspaceRepository, workspace: str, crm_id: PageId, folder: tuple[str, str], kind) -> list[Page]:
    folder_id = crm_id.child(folder[0])
    if not repository.page_exists(workspace, folder_id):
        return []
    pages = (repository.get_page(workspace, child.id) for child in repository.list_children(workspace, folder_id))
    return [page for page in pages if kind(page)]


def titles_in(repository: WorkspaceRepository, workspace: str, crm_id: PageId, folder: tuple[str, str]) -> dict[str, PageSummary]:
    """Les fiches d'un dossier du CRM, par le nom de leur page (aucune si le dossier n'existe pas encore)."""
    folder_id = crm_id.child(folder[0])
    if not repository.page_exists(workspace, folder_id):
        return {}
    return {child.id.segments[-1]: child for child in repository.list_children(workspace, folder_id)}


def actions_of(repository: WorkspaceRepository, workspace: str, crm_id: PageId) -> list[ActionEntry]:
    """Les actions du CRM, chacune avec ses personnes ; une action rendue illisible à la main (statut inconnu…), ou supprimée
    pendant la lecture, est laissée de côté."""
    entries = card_entries(repository, workspace, crm_id.child(ACTIONS_FOLDER[0]), is_action, action_of, (InvalidAction,))
    people = titles_in(repository, workspace, crm_id, PEOPLE_FOLDER)
    companies = {name: page.title for name, page in titles_in(repository, workspace, crm_id, COMPANIES_FOLDER).items()}
    pages = _note_pages(repository, workspace) if any(action.notes for _, action in entries) else {}
    return [ActionEntry(page.id, page.version, action, person_lines(crm_id, action, people, companies),
                        tuple(ActionNoteLine(title, pages.get(normalize(title))) for title in action.notes)) for page, action in entries]


def _note_pages(repository: WorkspaceRepository, workspace: str) -> dict[str, PageId]:
    """Les pages du workspace par leur titre (sans compter majuscules ni accents) : la première de chaque titre."""
    pages: dict[str, PageId] = {}
    for summary in repository.page_titles(workspace):
        pages.setdefault(normalize(summary.title), summary.id)
    return pages


def person_lines(crm_id: PageId, action: Action, people: Mapping[str, PageSummary], companies: Mapping[str, str]) -> tuple[ActionPersonLine, ...]:
    """Les personnes de l'action qui sont encore dans le CRM, avec leur entreprise du moment."""
    return tuple(
        ActionPersonLine(people[p.person], *company_ref(crm_id, p.company, companies, missing=p.company or NODATA))
        for p in action.persons if p.person in people
    )


def property_of(page: Page, name: str) -> str:
    return next((p.value for p in page.properties if p.name == name), "")


def tags_of(page: Page) -> tuple[str, ...]:
    """Les tags d'une fiche (le CRM, une entreprise, une personne, un projet) : sa propriété « tags »."""
    return tags_from(property_of(page, TAGS_PROPERTY))


def crm_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    return checked_page(repository, workspace, page_id, is_crm, NotACrm, "un CRM")


def person_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    return checked_page(repository, workspace, page_id, is_person, NotAPerson, "une personne d'un CRM")


def crm_steps(repository: WorkspaceRepository, workspace: str, crm_id: PageId) -> tuple[str, ...]:
    """Les étapes du CRM (ses colonnes entre TODO et Done)."""
    steps, _ = repository.read_typed(workspace, crm_id, CRM_TYPE)
    return steps


def crm_statuses(repository: WorkspaceRepository, workspace: str, crm_id: PageId) -> tuple[str, ...]:
    return statuses_of(crm_steps(repository, workspace, crm_id))


def check_status(repository: WorkspaceRepository, workspace: str, crm_id: PageId, status: str) -> None:
    """InvalidAction si ce statut n'est pas une colonne de ce CRM."""
    statuses = crm_statuses(repository, workspace, crm_id)
    if status not in statuses:
        raise InvalidAction(f"statut inconnu : {status} (au choix : {', '.join(statuses)})")


def project_id_of(action_id: PageId, project: str) -> PageId:
    """La page du projet (son nom) d'une action : dans le dossier des projets du CRM de l'action."""
    return crm_of(action_id).child(PROJECTS_FOLDER[0]).child(project)


def action_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    return checked_page(repository, workspace, page_id, is_action, NotAnAction, "une action d'un CRM")


def company_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    return checked_page(repository, workspace, page_id, is_company, NotACompany, "une entreprise d'un CRM")


def person_entries(repository: WorkspaceRepository, workspace: str, crm_id: PageId, persons) -> tuple[ActionPerson, ...]:
    """Les personnes à donner à une action (leurs pages, du CRM) avec leur entreprise de ce moment (NODATA : vide) ; une page
    qui n'est pas une personne de ce CRM : NotAPerson. Sans doublon."""
    entries = []
    for person_id in persons:
        if crm_of(person_id) != crm_id:
            raise NotAPerson(f"« {person_id.segments[-1]} » n'est pas une personne de ce CRM")
        company = company_of(person_page(repository, workspace, person_id))
        entries.append(ActionPerson(person_id.segments[-1], "" if company == NODATA else company))
    return tuple(entries)

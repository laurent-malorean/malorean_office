"""Ce que les cas d'usage du CRM ont en commun : où est chaque fiche, les dossiers du CRM, la lecture de ses pages."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from wiki.application.ports import AlreadyExists, TrashEntry, WorkspaceRepository
from wiki.domain.crm import (
    ACTIONS_FOLDER,
    COMPANIES_FOLDER,
    CRM_TYPE,
    FOLDER_TYPE,
    NODATA,
    PROJECTS_FOLDER,
    Action,
    InvalidAction,
    NotACompany,
    NotACrm,
    NotAnAction,
    NotAPerson,
    NotAProject,
    action_of,
    is_action,
    is_company,
    is_crm,
    is_person,
    is_project,
    project_color_of,
    statuses_of,
)
from wiki.domain.model import (
    TYPE_PROPERTY,
    InvalidProperty,
    Page,
    PageId,
    PageSummary,
)



@dataclass(frozen=True)
class ActionEntry:
    """Une action avec de quoi la modifier : sa page et sa version."""

    id: PageId
    version: str
    action: Action


@dataclass(frozen=True)
class ProjectLine:
    """Un projet du CRM dans sa liste : sa page, sa couleur (vide si le fichier a été modifié à la main) et sa version,
    pour le modifier."""

    page: PageSummary
    color: str
    version: str = ""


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
    return tuple(ProjectLine(p.summary, project_color_of(p), p.version) for p in project_pages(repository, workspace, crm_id))


def project_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_project(page):
        raise NotAProject(f"« {page.title} » n'est pas un projet d'un CRM")
    return page


def project_in(repository: WorkspaceRepository, workspace: str, crm_id: PageId, project_id: PageId) -> None:
    """Un projet de ce CRM, sinon NotAProject."""
    if project_id.parent != crm_id.child(PROJECTS_FOLDER[0]) or not repository.page_exists(workspace, project_id):
        raise NotAProject(f"« {project_id.segments[-1]} » n'est pas un projet de ce CRM")
    project_page(repository, workspace, project_id)


def folder_of(repository: WorkspaceRepository, workspace: str, crm_id: PageId, folder: tuple[str, str]) -> PageId:
    """Le dossier du CRM, créé s'il manque (avec la fiche qui en a besoin la première)."""
    name, title = folder
    folder_id = crm_id.child(name)
    if not repository.page_exists(workspace, folder_id):
        try:
            repository.create_page(workspace, folder_id, title, "", {TYPE_PROPERTY: FOLDER_TYPE})
        except AlreadyExists:
            pass  # créé entre-temps par un autre geste
    return folder_id


def pages_of(repository: WorkspaceRepository, workspace: str, crm_id: PageId, folder: tuple[str, str], kind) -> list[Page]:
    folder_id = crm_id.child(folder[0])
    if not repository.page_exists(workspace, folder_id):
        return []
    pages = (repository.get_page(workspace, child.id) for child in repository.list_children(workspace, folder_id))
    return [page for page in pages if kind(page)]


def actions_of(repository: WorkspaceRepository, workspace: str, crm_id: PageId) -> list[ActionEntry]:
    """Les actions du CRM ; une action rendue illisible à la main (statut inconnu…) est laissée de côté."""
    entries = []
    for page in pages_of(repository, workspace, crm_id, ACTIONS_FOLDER, is_action):
        try:
            entries.append(ActionEntry(page.id, page.version, action_of(page)))
        except InvalidAction:
            continue
    return entries


def property_of(page: Page, name: str) -> str:
    return next((p.value for p in page.properties if p.name == name), "")


def crm_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_crm(page):
        raise NotACrm(f"« {page.title} » n'est pas un CRM")
    return page


def owner_of(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> tuple[PageId, Page | None]:
    """Le CRM et la personne d'une action à créer : page_id est une personne (le CRM est au-dessus d'elle) ou le CRM lui-même
    (une action sans personne)."""
    if is_crm(repository.get_page(workspace, page_id)):
        return page_id, None
    return crm_of(page_id), person_page(repository, workspace, page_id)


def person_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_person(page):
        raise NotAPerson(f"« {page.title} » n'est pas une personne d'un CRM")
    return page


def run_intent(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str], steps) -> TrashEntry | None:
    """Un geste sur plusieurs fichiers : noté, fait (steps(dépôt, workspace, geste), chaque étape refaite sans dommage), puis
    oublié ; s'il est interrompu, FinishIntents le termine au lancement suivant."""
    intent_id = repository.note_intent(workspace, intent)
    result = steps(repository, workspace, intent)
    repository.clear_intent(workspace, intent_id)
    return result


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
    page = repository.get_page(workspace, page_id)
    if not is_action(page):
        raise NotAnAction(f"« {page.title} » n'est pas une action d'un CRM")
    return page


def company_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_company(page):
        raise NotACompany(f"« {page.title} » n'est pas une entreprise d'un CRM")
    return page

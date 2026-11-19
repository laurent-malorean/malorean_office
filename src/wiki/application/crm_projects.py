"""Les projets d'un CRM : créer, changer le nom et la couleur, supprimer (ses actions passent à « Sans projet »)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from wiki.application.ports import TrashEntry, WorkspaceRepository
from wiki.domain.crm import (
    ACTION_TYPE,
    COLOR_PROPERTY,
    PROJECT_COLORS,
    PROJECT_TYPE,
    PROJECTS_FOLDER,
    Project,
    TooManyProjects,
    free_color,
    project_color_of,
)
from wiki.domain.model import (
    TYPE_PROPERTY,
    PageId,
    PageSummary,
    clean_title,
    page_name,
)
from wiki.application.crm_common import actions_of, check_color_free, crm_of, crm_page, folder_of, project_page, project_pages



class CreateProject:
    """Crée un projet dans le CRM : un nom (unique dans le CRM) et une couleur de la palette, jamais celle d'un autre
    projet du CRM ; sans couleur donnée, la première libre. Un CRM a 20 projets au plus."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, crm_id: PageId, title: str, color: str | None = None) -> PageSummary:
        title = clean_title(title)
        crm_page(self._repository, workspace, crm_id)
        existing = project_pages(self._repository, workspace, crm_id)
        if len(existing) >= len(PROJECT_COLORS):
            raise TooManyProjects(f"un CRM a {len(PROJECT_COLORS)} projets au plus : supprimez-en un avant d'en créer un autre")
        project = Project(title, color or free_color(project_color_of(p) for p in existing))
        check_color_free(existing, project.color)
        project_id = folder_of(self._repository, workspace, crm_id, PROJECTS_FOLDER).child(page_name(title))
        self._repository.create_page(workspace, project_id, project.title, "", {TYPE_PROPERTY: PROJECT_TYPE, COLOR_PROPERTY: project.color})
        return PageSummary(project_id, project.title)


class ChangeProject:
    """Change le nom et/ou la couleur d'un projet, en une version ; la couleur d'un autre projet du CRM est refusée.
    Rend la nouvelle version."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, project_id: PageId, version: str, *, title: str | None = None, color: str | None = None) -> str:
        page = project_page(self._repository, workspace, project_id)
        others = [p for p in project_pages(self._repository, workspace, crm_of(project_id)) if p.id != project_id]
        project = Project(page.title if title is None else title, project_color_of(page) if color is None else color)
        check_color_free(others, project.color)
        return self._repository.write_typed(workspace, project_id, PROJECT_TYPE, project, version)


class DeleteProject:
    """Envoie un projet à la corbeille ; ses actions passent à « Sans projet » (elles ne sont jamais supprimées). La
    restaurer ne les y remet pas. Un geste sur plusieurs fichiers : noté, puis terminé au lancement suivant s'il est
    interrompu (FinishIntents)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, project_id: PageId) -> TrashEntry:
        project_page(self._repository, workspace, project_id)
        intent = {"geste": DELETE_PROJECT, "projet": str(project_id)}
        intent_id = self._repository.note_intent(workspace, intent)
        entry = delete_project(self._repository, workspace, intent)
        self._repository.clear_intent(workspace, intent_id)
        return entry


DELETE_PROJECT = "supprimer-projet"


def delete_project(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str]) -> TrashEntry | None:
    """Les étapes de la suppression d'un projet, chacune refaite sans dommage : ses actions encore dedans passent à
    « Sans projet », puis le projet va à la corbeille s'il n'y est pas déjà."""
    project_id = PageId.parse(intent["projet"])
    name = project_id.segments[-1]
    for entry in actions_of(repository, workspace, crm_of(project_id)):
        if entry.action.project == name:
            repository.write_typed(workspace, entry.id, ACTION_TYPE, replace(entry.action, project=""), entry.version)
    if repository.page_exists(workspace, project_id):
        return repository.trash_page(workspace, project_id)
    return None

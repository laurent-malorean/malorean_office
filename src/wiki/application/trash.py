"""Cas d'usage : la corbeille. Mettre une page à la corbeille avec ses sous-pages, la restaurer, supprimer pour de bon."""

from __future__ import annotations

from wiki.application.crm import DeleteCompany
from wiki.application.crm_person import DeletePerson
from wiki.application.crm_projects import DeleteProject
from wiki.application.ports import TrashEntryNotFound, WorkspaceRepository
from wiki.domain.crm import is_company, is_fiche_folder, is_person, is_project
from wiki.domain.model import (
    CannotDeleteMainPage,
    PageId,
    TrashEntry,
)


class DeletePage:
    """Envoie une page et ses pages enfants dans la corbeille ; les liens vers elles ne mènent plus nulle part."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> TrashEntry:
        if page_id == self._repository.get_workspace(workspace).main_page:
            raise CannotDeleteMainPage("la page principale ne peut pas être supprimée")
        page = self._repository.get_page(workspace, page_id)
        if is_company(page):  # ses personnes passent à NODATA
            return DeleteCompany(self._repository)(workspace, page_id)
        if is_person(page):  # elle est retirée de ses actions, qui restent
            return DeletePerson(self._repository)(workspace, page_id)
        if is_project(page):  # ses actions passent à « Sans projet »
            return DeleteProject(self._repository)(workspace, page_id)
        return self._repository.trash_page(workspace, page_id)


class ListTrash:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str) -> list[TrashEntry]:
        return self._repository.list_trash(workspace)


class PurgeTrash:
    """Supprime pour de bon des entrées de la corbeille : toutes, ou aucune si l'une n'y est pas."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, entry_ids: list[str]) -> None:
        present = {e.id for e in self._repository.list_trash(workspace)}
        for entry_id in entry_ids:
            if entry_id not in present:
                raise TrashEntryNotFound(entry_id)
        for entry_id in dict.fromkeys(entry_ids):
            self._repository.purge_trash(workspace, entry_id)


class RestorePage:
    """Restaure une page avec ses enfants : à sa place si sa page parente existe, sinon sous la page principale
    (ses liens, et ceux de ses enfants, sont alors récrits pour mener aux mêmes pages)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def _exists(self, workspace: str, page_id: PageId) -> bool:
        """La page parente existe ; un dossier de fiches (sans page) existe tant que son CRM existe : la fiche y revient."""
        if self._repository.page_exists(workspace, page_id):
            return True
        return is_fiche_folder(page_id) and self._repository.page_exists(workspace, page_id.parent)

    def __call__(self, workspace: str, entry_id: str) -> PageId:
        entry = next((e for e in self._repository.list_trash(workspace) if e.id == entry_id), None)
        if entry is None:
            raise TrashEntryNotFound(entry_id)
        parent = entry.original.parent
        if parent is None or not self._exists(workspace, parent):
            parent = self._repository.get_workspace(workspace).main_page
        return self._repository.restore_page(workspace, entry_id, parent)

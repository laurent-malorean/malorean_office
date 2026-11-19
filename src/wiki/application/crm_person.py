"""La personne d'une action du CRM : facultative, et changeable après coup."""

from __future__ import annotations

from dataclasses import replace

from wiki.application.crm_common import action_page, crm_of, person_page
from wiki.application.ports import WorkspaceRepository
from wiki.domain.crm import ACTION_TYPE, NotAPerson, action_of, company_of
from wiki.domain.model import PageId


class AssignPerson:
    """Donne une personne à une action, ou la lui retire (None : sans personne). L'entreprise de l'action est fixée par le wiki :
    celle de la personne à ce moment, aucune sans personne. Sur la version donnée : une modification faite entre-temps est refusée."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, action_id: PageId, person_id: PageId | None, version: str) -> str:
        action = action_of(action_page(self._repository, workspace, action_id))
        if person_id is None:
            changed = replace(action, person="", company="")
        else:
            person = person_page(self._repository, workspace, person_id)
            if crm_of(person_id) != crm_of(action_id):
                raise NotAPerson(f"« {person.title} » n'est pas une personne de ce CRM")
            changed = replace(action, person=person_id.segments[-1], company=company_of(person))
        return self._repository.write_typed(workspace, action_id, ACTION_TYPE, changed, version)

"""Les personnes d'une action du CRM : zéro, une ou plusieurs, qu'on donne et qu'on retire après coup."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from wiki.application.crm_common import action_page, actions_of, crm_of, person_entries, person_page
from wiki.application.intent_log import run_intent
from wiki.application.ports import TrashEntry, WorkspaceRepository
from wiki.domain.crm import ACTION_TYPE, ActionPerson, action_of, has_person
from wiki.domain.model import PageId


class AssignPersons:
    """Donne à une action les personnes voulues (leurs pages, dans l'ordre) : celles qui y sont déjà gardent leur entreprise du
    moment, celles qu'on donne entrent avec leur entreprise de ce moment (NODATA sans entreprise), les autres sont retirées.
    Sur la version donnée : une modification faite entre-temps est refusée."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, action_id: PageId, persons: Sequence[PageId], version: str) -> str:
        action = action_of(action_page(self._repository, workspace, action_id))
        known = {p.person: p for p in action.persons}
        wanted = person_entries(self._repository, workspace, crm_of(action_id), persons)
        kept: tuple[ActionPerson, ...] = tuple(known.get(p.person, p) for p in wanted)
        if kept == action.persons:
            return version  # rien ne change : rien n'est écrit
        return self._repository.write_typed(workspace, action_id, ACTION_TYPE, replace(action, persons=kept), version)


DELETE_PERSON = "supprimer-personne"


class DeletePerson:
    """Envoie une personne à la corbeille et la retire de chacune de ses actions, qui restent. La restaurer ne la remet pas dans
    ses actions. Un geste sur plusieurs fichiers : noté, puis terminé au lancement suivant s'il est interrompu (FinishIntents)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, person_id: PageId) -> TrashEntry:
        person_page(self._repository, workspace, person_id)
        return run_intent(self._repository, workspace, {"geste": DELETE_PERSON, "personne": str(person_id)}, delete_person)


def delete_person(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str]) -> TrashEntry | None:
    """Les étapes de la suppression d'une personne, chacune refaite sans dommage : elle est retirée des actions qui la nomment
    encore, puis sa fiche va à la corbeille si elle n'y est pas déjà."""
    person_id = PageId.parse(intent["personne"])
    name = person_id.segments[-1]
    for entry in actions_of(repository, workspace, crm_of(person_id)):
        if has_person(entry.action, name):
            kept = tuple(p for p in entry.action.persons if p.person != name)
            repository.write_typed(workspace, entry.id, ACTION_TYPE, replace(entry.action, persons=kept), entry.version)
    if repository.page_exists(workspace, person_id):
        return repository.trash_page(workspace, person_id)
    return None

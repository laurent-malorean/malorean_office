"""Les gestes sur plusieurs fichiers interrompus (arrêt du wiki) : terminés au lancement, pour chaque workspace, par leurs étapes
(chacune se refait sans dommage)."""

from __future__ import annotations

from wiki.application.crm import DELETE_COMPANY, delete_company
from wiki.application.crm_projects import DELETE_PROJECT, delete_project
from wiki.application.crm_steps import CHANGE_STEPS, apply_steps
from wiki.application.kanbans import ARRANGE_BOARD, CHANGE_COLUMNS, apply_columns, arrange_board
from wiki.application.ports import WorkspaceRepository

# Chaque geste interrompu se termine par ses étapes : le nom du geste → ses étapes.
_INTENT_STEPS = {
    DELETE_COMPANY: delete_company, DELETE_PROJECT: delete_project, CHANGE_STEPS: apply_steps,
    CHANGE_COLUMNS: apply_columns, ARRANGE_BOARD: arrange_board,
}


class FinishIntents:
    """Termine les gestes interrompus (arrêt du wiki) : au lancement, pour chaque workspace."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str) -> None:
        for intent_id, intent in self._repository.pending_intents(workspace):
            if steps := _INTENT_STEPS.get(intent.get("geste", "")):
                steps(self._repository, workspace, intent)
                self._repository.clear_intent(workspace, intent_id)

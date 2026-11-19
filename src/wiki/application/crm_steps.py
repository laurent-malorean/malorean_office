"""Les étapes d'un CRM : ses colonnes entre TODO et Done, à lui. On les ajoute, les renomme, les retire, les réordonne."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace

from wiki.application.crm_common import actions_of, crm_page, crm_steps
from wiki.application.intent_log import run_intent
from wiki.application.ports import WorkspaceRepository
from wiki.domain.board_columns import ColumnChange, column_plan
from wiki.domain.crm import ACTION_TYPE, CRM_TYPE, FIRST_STATUS, InvalidSteps, check_steps
from wiki.domain.model import PageId

CHANGE_STEPS = "changer-etapes"


class ChangeSteps:
    """Donne au CRM la liste d'étapes voulue, dans cet ordre. Une étape renommée garde ses actions ; une étape retirée renvoie les
    siennes en TODO (et leur place à la main s'efface). Un geste sur plusieurs fichiers : noté, puis terminé au lancement suivant
    s'il est interrompu (FinishIntents). InvalidSteps, sans rien changer, si la liste est mauvaise."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, crm_id: PageId, steps: Sequence[ColumnChange]) -> None:
        crm_page(self._repository, workspace, crm_id)
        names = check_steps([step.name for step in steps])
        columns = column_plan(crm_steps(self._repository, workspace, crm_id), steps, names, InvalidSteps, "une étape", "ce CRM")
        plan = {
            "etapes": json.dumps([{"name": name, "was": step.was} for name, step in zip(names, steps, strict=True)]),
            "retirees": json.dumps(list(columns.removed)),
        }
        run_intent(self._repository, workspace, {"geste": CHANGE_STEPS, "crm": str(crm_id), **plan}, apply_steps)


def apply_steps(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str]) -> None:
    """Les étapes du changement, chacune refaite sans dommage : les actions des étapes renommées prennent le nouveau nom, celles des
    étapes retirées repartent en TODO, puis la liste d'étapes est écrite sur la page du CRM."""
    crm_id = PageId.parse(intent["crm"])
    plan = json.loads(intent["etapes"])
    renames = {step["was"]: step["name"] for step in plan if step["was"] and step["was"] != step["name"]}
    removed = set(json.loads(intent["retirees"]))
    for entry in actions_of(repository, workspace, crm_id):
        status = entry.action.status
        if status in renames:
            changed = replace(entry.action, status=renames[status])  # même colonne, autre nom : sa place choisie reste
        elif status in removed:
            changed = replace(entry.action, status=FIRST_STATUS, rank=None)
        else:
            continue
        repository.write_typed(workspace, entry.id, ACTION_TYPE, changed, entry.version)
    _, version = repository.read_typed(workspace, crm_id, CRM_TYPE)
    repository.write_typed(workspace, crm_id, CRM_TYPE, tuple(step["name"] for step in plan), version)

"""Les étapes d'un CRM : ses colonnes entre TODO et Done, à lui. On les ajoute, les renomme, les retire, les réordonne."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from wiki.application.crm_common import actions_of, crm_page, crm_steps, run_intent
from wiki.application.ports import WorkspaceRepository
from wiki.domain.crm import ACTION_TYPE, CRM_TYPE, FIRST_STATUS, InvalidSteps, check_steps
from wiki.domain.model import PageId

CHANGE_STEPS = "changer-etapes"


@dataclass(frozen=True)
class Step:
    """Une étape de la liste voulue : son nom, et was : le nom qu'elle portait (renommée) ; None : une étape neuve."""

    name: str
    was: str | None = None


class ChangeSteps:
    """Donne au CRM la liste d'étapes voulue, dans cet ordre. Une étape renommée garde ses actions ; une étape retirée renvoie les
    siennes en TODO (et leur place à la main s'efface). Un geste sur plusieurs fichiers : noté, puis terminé au lancement suivant
    s'il est interrompu (FinishIntents). InvalidSteps, sans rien changer, si la liste est mauvaise."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, crm_id: PageId, steps: Sequence[Step]) -> None:
        crm_page(self._repository, workspace, crm_id)
        names = check_steps([step.name for step in steps])
        old = crm_steps(self._repository, workspace, crm_id)
        for step in steps:
            if step.was is not None and step.was not in old:
                raise InvalidSteps(f"« {step.was} » n'est pas une étape de ce CRM")
            if step.name in old and step.was != step.name:  # un nom pris par une autre étape : les renommages se mêleraient
                raise InvalidSteps(f"« {step.name} » est déjà une étape de ce CRM : renommez ou retirez-la d'abord, en deux fois")
        kept = {step.was for step in steps if step.was is not None}
        plan = {
            "etapes": json.dumps([{"name": name, "was": step.was} for name, step in zip(names, steps, strict=True)]),
            "retirees": json.dumps([step for step in old if step not in kept]),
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

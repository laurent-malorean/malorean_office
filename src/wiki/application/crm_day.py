"""Ma journée : les actions en retard et à faire aujourd'hui de tous les CRM d'un workspace."""

from __future__ import annotations

from dataclasses import dataclass

from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.crm import CrmAction, OpenCrm
from wiki.application.crm_urgency import ActionUrgency
from wiki.application.ports import Clock, WorkspaceRepository
from wiki.domain.crm import ACTIONS_FOLDER, is_crm
from wiki.domain.model import PageId, PageSummary


@dataclass(frozen=True)
class DayAction:
    entry: CrmAction
    late_days: int  # 0 : à faire aujourd'hui
    due_today: bool


@dataclass(frozen=True)
class DayCrm:
    page: PageSummary
    actions: tuple[DayAction, ...]  # la plus en retard d'abord, puis celles du jour
    company_titles: dict[str, str]


@dataclass(frozen=True)
class DayView:
    today: str
    crms: tuple[DayCrm, ...]  # seulement ceux qui ont des actions à montrer


class OpenDay:
    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._open_crm = OpenCrm(repository)
        self._urgency = ActionUrgency(clock)

    def __call__(self, workspace: str) -> DayView:
        crms = (self._of(workspace, crm_id) for crm_id in self._crm_ids(workspace))
        return DayView(self._urgency.today, tuple(c for c in crms if c.actions))

    def _crm_ids(self, workspace: str) -> list[PageId]:
        """Les CRM : le parent d'un dossier des actions qui est bien un CRM (aucune page lue pour les autres)."""
        parents = (p.id.parent for p in self._repository.page_titles(workspace) if p.id.segments[-1] == ACTIONS_FOLDER[0])
        return [parent for parent in parents if parent.segments and is_crm(self._repository.get_page(workspace, parent))]

    def _of(self, workspace: str, crm_id: PageId) -> DayCrm:
        view = self._open_crm(workspace, crm_id)
        shown = [DayAction(a, u.late_days, u.due_today) for a in view.actions for u in [self._urgency.of(a.action)]]
        shown = sorted((a for a in shown if a.late_days or a.due_today), key=lambda a: (a.entry.action.date, str(a.entry.id)))
        return DayCrm(view.page, tuple(shown), dict(view.company_titles))

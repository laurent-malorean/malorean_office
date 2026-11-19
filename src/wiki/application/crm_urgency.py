"""L'urgence des actions d'un CRM : de combien une action en cours est en retard, si elle est à faire aujourd'hui. Le jour
vient de l'horloge injectée : la règle (domaine) ne la lit jamais, et les adaptateurs (écran, MCP) ne la recalculent pas."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.ports import Clock
from wiki.domain.crm import Action, is_due_today, late_days


@dataclass(frozen=True)
class Urgency:
    late_days: int  # 0 : pas en retard
    due_today: bool


class ActionUrgency:
    def __init__(self, clock: Clock = SYSTEM_CLOCK) -> None:
        self._clock = clock

    @property
    def today(self) -> str:
        return self._clock.today()

    def of(self, action: Action) -> Urgency:
        today = self.today
        return Urgency(late_days(action, today), is_due_today(action, today))

    def counts(self, actions: Iterable[Action]) -> tuple[int, int]:
        """Combien d'actions sont en retard, combien sont à faire aujourd'hui."""
        urgencies = [self.of(a) for a in actions]
        return sum(u.late_days > 0 for u in urgencies), sum(u.due_today for u in urgencies)

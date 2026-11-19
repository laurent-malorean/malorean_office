"""Planning mensuel : crée la page d'un mois sous une page, à un endroit de celle-ci (son lien y apparaît)."""

from __future__ import annotations

from wiki.application.ports import WorkspaceRepository
from wiki.application.writing import CreateChildPage
from wiki.domain.model import PageId, PageSummary
from wiki.domain.planning import monthly_plan, monthly_title, parse_month


class CreateMonthlyPlan:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._create = CreateChildPage(repository)

    def __call__(self, workspace: str, parent_id: PageId, month: str, position: int, version: str) -> PageSummary:
        """month : « AAAA-MM ». Un mois qui a déjà sa page n'est pas écrasé (AlreadyExists)."""
        year, number = parse_month(month)
        return self._create(workspace, parent_id, monthly_title(year, number), position, version, monthly_plan(year, number))

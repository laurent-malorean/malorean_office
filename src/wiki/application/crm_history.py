"""L'historique d'une action : ses changements de statut et de date, tirés des versions de sa page."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from wiki.application.ports import History, WorkspaceRepository
from wiki.domain.crm import Action, InvalidAction, NotAnAction, action_changes, action_of, is_action
from wiki.domain.model import PageId


@dataclass(frozen=True)
class ActionChange:
    when: datetime
    author: str
    field: str  # status, date, ou created (la première version)
    before: str
    after: str


class ActionHistory:
    """Les changements, du plus récent au plus ancien ; la dernière ligne est la création."""

    def __init__(self, repository: WorkspaceRepository, history: History) -> None:
        self._repository = repository
        self._history = history

    def __call__(self, workspace: str, action_id: PageId) -> list[ActionChange]:
        page = self._repository.get_page(workspace, action_id)
        if not is_action(page):
            raise NotAnAction(f"« {page.title} » n'est pas une action d'un CRM")
        groups: list[list[ActionChange]] = []  # un groupe par version, pour garder l'ordre statut puis date
        previous: Action | None = None
        for version in reversed(self._history.versions(workspace, action_id)):
            action = self._action_at(workspace, action_id, version.id)
            if action is None:
                continue
            if previous is None:
                groups.append([ActionChange(version.date, version.author, "created", "", f"{action.status} · {action.date}")])
            else:
                groups.append([ActionChange(version.date, version.author, *change) for change in action_changes(previous, action)])
            previous = action
        return [change for group in reversed(groups) for change in group]

    def _action_at(self, workspace: str, action_id: PageId, version_id: str) -> Action | None:
        text = self._history.page_at(workspace, action_id, version_id)
        try:
            return action_of(self._repository.page_from_text(workspace, action_id, text))
        except InvalidAction:
            return None  # une version qui n'était pas (encore) une action valide n'a rien à dire

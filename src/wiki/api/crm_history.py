"""L'historique d'une action : ses changements de statut et de date."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from wiki.api.errors import parse_page_id
from wiki.application.crm_history import ActionChange, ActionHistory
from wiki.application.ports import History, WorkspaceRepository


class ActionChangeOut(BaseModel):
    when: datetime
    author: str
    field: str  # status, date ou created
    before: str
    after: str

    @classmethod
    def of(cls, change: ActionChange) -> ActionChangeOut:
        return cls(when=change.when, author=change.author, field=change.field, before=change.before, after=change.after)


def action_history_routes(repository: WorkspaceRepository, history: History | None) -> APIRouter:
    router = APIRouter()

    @router.get("/api/workspaces/{workspace}/crm-action-history/{page_id:path}")
    def action_history(workspace: str, page_id: str) -> list[ActionChangeOut]:
        if history is None:
            return []
        return [ActionChangeOut.of(c) for c in ActionHistory(repository, history)(workspace, parse_page_id(page_id))]

    return router

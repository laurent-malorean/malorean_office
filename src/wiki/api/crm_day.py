"""Ma journée : les actions en retard et à faire aujourd'hui de tous les CRM d'un workspace."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from wiki.api.crm import ActionOut
from wiki.application.crm_day import DayView, OpenDay
from wiki.application.ports import WorkspaceRepository


class DayActionOut(ActionOut):
    late_days: int  # 0 : à faire aujourd'hui
    due_today: bool


class DayCrmOut(BaseModel):
    id: str
    title: str
    actions: list[DayActionOut]


class DayOut(BaseModel):
    today: str
    crms: list[DayCrmOut]

    @classmethod
    def of(cls, view: DayView) -> DayOut:
        return cls(today=view.today, crms=[
            DayCrmOut(id=str(c.page.id), title=c.page.title, actions=[
                DayActionOut(**ActionOut.of(a.entry, c.company_titles).model_dump(), late_days=a.late_days, due_today=a.due_today)
                for a in c.actions])
            for c in view.crms])


def day_routes(repository: WorkspaceRepository) -> APIRouter:
    router = APIRouter()
    open_day = OpenDay(repository)

    @router.get("/api/workspaces/{workspace}/my-day")
    def my_day(workspace: str) -> DayOut:
        return DayOut.of(open_day(workspace))

    return router

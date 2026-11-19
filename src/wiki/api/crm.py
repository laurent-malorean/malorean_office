"""Routes du CRM (un type de page du wiki) : créer un CRM sous une page, l'ouvrir (ses personnes, le Kanban de ses
actions), créer une personne, l'ouvrir, enregistrer ses notes ; ajouter une action (une page), la modifier, l'envoyer
à la corbeille."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from wiki.api.errors import parse_page_id
from wiki.api.schemas import BlockOut, ChildPageIn, PageSummaryOut, block_out
from wiki.application.crm import (
    ActionEntry,
    AddAction,
    CreateCrm,
    CreatePerson,
    CrmView,
    DeleteAction,
    OpenCrm,
    OpenPerson,
    PersonView,
    SaveNotes,
    UpdateAction,
)
from wiki.application.ports import WorkspaceRepository
from wiki.domain.crm import CHANNELS, STATUSES, Action


class LatestOut(BaseModel):
    date: str
    direction: str
    status: str
    title: str


class PersonLineOut(BaseModel):
    id: str
    title: str
    company: str
    function: str
    latest: LatestOut | None


class ActionOut(BaseModel):
    """Une action, avec sa page et sa version pour la modifier ; dans le Kanban du CRM, avec sa personne."""

    id: str
    version: str
    direction: str
    status: str
    date: str
    title: str
    channel: str
    description: str
    author: str
    company: str
    person: PageSummaryOut | None = None

    @classmethod
    def of(cls, entry: ActionEntry) -> ActionOut:
        a = entry.action
        person = getattr(entry, "person", None)
        return cls(id=str(entry.id), version=entry.version, direction=a.direction, status=a.status, date=a.date,
                   title=a.title, channel=a.channel, description=a.description, author=a.author, company=a.company,
                   person=PageSummaryOut.of(person) if person else None)


class CrmOut(BaseModel):
    id: str
    title: str
    people: list[PersonLineOut]
    actions: list[ActionOut]
    statuses: list[str] = list(STATUSES)
    channels: list[str] = list(CHANNELS)

    @classmethod
    def of(cls, view: CrmView) -> CrmOut:
        def latest(a: Action | None) -> LatestOut | None:
            return a and LatestOut(date=a.date, direction=a.direction, status=a.status, title=a.title)

        return cls(id=str(view.page.id), title=view.page.title, people=[
            PersonLineOut(id=str(p.page.id), title=p.page.title, company=p.company, function=p.function,
                          latest=latest(p.latest))
            for p in view.people
        ], actions=[ActionOut.of(a) for a in view.actions])


class PersonOut(BaseModel):
    id: str
    title: str
    version: str
    crm: PageSummaryOut
    company: str
    fields: dict[str, str]
    notes: str
    notes_blocks: list[BlockOut]
    actions: list[ActionOut]
    statuses: list[str] = list(STATUSES)
    channels: list[str] = list(CHANNELS)

    @classmethod
    def of(cls, view: PersonView) -> PersonOut:
        return cls(
            id=str(view.page.id), title=view.page.title, version=view.version, crm=PageSummaryOut.of(view.crm),
            company=view.company, fields=dict(view.fields), notes=view.notes,
            notes_blocks=[block_out(b) for b in view.notes_blocks], actions=[ActionOut.of(a) for a in view.actions],
        )


class PersonIn(BaseModel):
    title: str
    fields: dict[str, str] = {}


class NewActionIn(BaseModel):
    direction: str
    status: str | None = None  # celui d'une action OUT (Done par défaut) ; une action IN naît en TODO
    date: str
    title: str
    channel: str = ""
    description: str = ""


class ActionIn(BaseModel):
    version: str
    direction: str
    status: str
    date: str
    title: str
    channel: str = ""
    description: str = ""


class NotesIn(BaseModel):
    version: str
    notes: str


class SavedOut(BaseModel):
    version: str


def crm_routes(repository: WorkspaceRepository) -> APIRouter:
    router = APIRouter()
    create_crm = CreateCrm(repository)
    open_crm = OpenCrm(repository)
    create_person = CreatePerson(repository)
    open_person = OpenPerson(repository)
    add_action = AddAction(repository)
    update_action = UpdateAction(repository)
    delete_action = DeleteAction(repository)
    save_notes = SaveNotes(repository)

    @router.post("/api/workspaces/{workspace}/crms/{page_id:path}", status_code=201)
    def new_crm(workspace: str, page_id: str, body: ChildPageIn) -> PageSummaryOut:
        """Un CRM créé sous la page, à un endroit de celle-ci (son lien y apparaît)."""
        return PageSummaryOut.of(create_crm(workspace, parse_page_id(page_id), body.title, body.position, body.version))

    @router.get("/api/workspaces/{workspace}/crm/{page_id:path}")
    def get_crm(workspace: str, page_id: str) -> CrmOut:
        return CrmOut.of(open_crm(workspace, parse_page_id(page_id)))

    @router.post("/api/workspaces/{workspace}/crm-people/{page_id:path}", status_code=201)
    def new_person(workspace: str, page_id: str, body: PersonIn) -> PageSummaryOut:
        return PageSummaryOut.of(create_person(workspace, parse_page_id(page_id), body.title, body.fields))

    @router.get("/api/workspaces/{workspace}/crm-person/{page_id:path}", response_model_exclude_none=True)
    def get_person(workspace: str, page_id: str) -> PersonOut:
        return PersonOut.of(open_person(workspace, parse_page_id(page_id)))

    @router.put("/api/workspaces/{workspace}/crm-notes/{page_id:path}")
    def put_notes(workspace: str, page_id: str, body: NotesIn) -> SavedOut:
        return SavedOut(version=save_notes(workspace, parse_page_id(page_id), body.notes, body.version))

    @router.post("/api/workspaces/{workspace}/crm-actions/{page_id:path}", status_code=201)
    def new_action(workspace: str, page_id: str, body: NewActionIn, request: Request) -> PageSummaryOut:
        """Une action de la personne : une page du dossier des actions, signée par la personne connectée."""
        return PageSummaryOut.of(add_action(
            workspace, parse_page_id(page_id), direction=body.direction, status=body.status, date=body.date,
            title=body.title, channel=body.channel, description=body.description, author=request.state.login,
        ))

    @router.put("/api/workspaces/{workspace}/crm-action/{page_id:path}")
    def put_action(workspace: str, page_id: str, body: ActionIn) -> SavedOut:
        return SavedOut(version=update_action(
            workspace, parse_page_id(page_id), body.version, direction=body.direction, status=body.status,
            date=body.date, title=body.title, channel=body.channel, description=body.description,
        ))

    @router.delete("/api/workspaces/{workspace}/crm-action/{page_id:path}", status_code=204)
    def remove_action(workspace: str, page_id: str) -> Response:
        """L'action va à la corbeille, d'où elle se restaure comme une page."""
        delete_action(workspace, parse_page_id(page_id))
        return Response(status_code=204)

    return router

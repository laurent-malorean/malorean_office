"""Routes du CRM (un type de page du wiki) : créer un CRM sous une page, l'ouvrir (ses personnes), créer une personne,
l'ouvrir, ajouter, modifier et supprimer ses actions, enregistrer ses notes."""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

from wiki.api.errors import parse_page_id
from wiki.api.schemas import BlockOut, ChildPageIn, PageSummaryOut, block_out
from wiki.application.crm import (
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


class CrmActionOut(BaseModel):
    """Une action du Kanban du CRM : sa personne, la version de sa fiche et sa place, pour la modifier."""

    person: PageSummaryOut
    version: str
    index: int
    direction: str
    status: str
    date: str
    title: str
    channel: str
    description: str
    author: str
    company: str


class CrmOut(BaseModel):
    id: str
    title: str
    people: list[PersonLineOut]
    actions: list[CrmActionOut]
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
        ], actions=[
            CrmActionOut(person=PageSummaryOut.of(a.person), version=a.version, index=a.index,
                         direction=a.action.direction, status=a.action.status, date=a.action.date, title=a.action.title,
                         channel=a.action.channel, description=a.action.description, author=a.action.author,
                         company=a.action.company)
            for a in view.actions
        ])


class ActionOut(BaseModel):
    direction: str
    status: str
    date: str
    title: str
    channel: str
    description: str
    author: str
    company: str
    description_blocks: list[BlockOut] | None = None  # la description mise en forme, pour l'affichage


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
        def blocks(of):
            return [block_out(b, view.missing_pages) for b in of]

        return cls(
            id=str(view.page.id), title=view.page.title, version=view.version, crm=PageSummaryOut.of(view.crm),
            company=view.company, fields=dict(view.fields), notes=view.person.notes,
            notes_blocks=blocks(view.notes_blocks),
            actions=[
                ActionOut(direction=a.direction, status=a.status, date=a.date, title=a.title, channel=a.channel,
                          description=a.description, author=a.author, company=a.company,
                          description_blocks=blocks(view.descriptions[i]) if i in view.descriptions else None)
                for i, a in enumerate(view.person.actions)
            ],
        )


class PersonIn(BaseModel):
    title: str
    fields: dict[str, str] = {}


class ActionIn(BaseModel):
    version: str
    direction: str
    status: str | None = None  # à la création : celui d'une action OUT (Done par défaut) ; une action IN naît en TODO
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

    @router.post("/api/workspaces/{workspace}/crm-actions/{page_id:path}", status_code=201)
    def new_action(workspace: str, page_id: str, body: ActionIn, request: Request) -> SavedOut:
        """L'action est signée par la personne connectée (ou la clé d'API)."""
        return SavedOut(version=add_action(
            workspace, parse_page_id(page_id), body.version, direction=body.direction, status=body.status,
            date=body.date, title=body.title, channel=body.channel, description=body.description,
            author=request.state.login,
        ))

    @router.put("/api/workspaces/{workspace}/crm-actions/{page_id:path}")
    def put_action(workspace: str, page_id: str, index: int, body: ActionIn) -> SavedOut:
        return SavedOut(version=update_action(
            workspace, parse_page_id(page_id), index, body.version, direction=body.direction,
            status=body.status or "", date=body.date, title=body.title, channel=body.channel,
            description=body.description,
        ))

    @router.delete("/api/workspaces/{workspace}/crm-actions/{page_id:path}")
    def remove_action(workspace: str, page_id: str, index: int, version: str) -> SavedOut:
        return SavedOut(version=delete_action(workspace, parse_page_id(page_id), index, version))

    @router.put("/api/workspaces/{workspace}/crm-notes/{page_id:path}")
    def put_notes(workspace: str, page_id: str, body: NotesIn) -> SavedOut:
        return SavedOut(version=save_notes(workspace, parse_page_id(page_id), body.notes, body.version))

    return router

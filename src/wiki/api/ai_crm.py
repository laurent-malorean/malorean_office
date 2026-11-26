"""Le CRM pour une IA (serveur MCP) : les réponses des outils, et les gestes faits sur la version du moment (une IA
ne suit pas les versions). Une fiche se désigne par sa page ; une action écrite par une IA est signée de sa clé."""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import BaseModel, Field

from wiki.application.ai_writing import CreatePageAtEnd
from wiki.application.crm import (
    ActionEntry,
    AddAction,
    NewAction,
    ChangeAction,
    ChangeCompany,
    CreateCompany,
    CreatePerson,
    OpenCompany,
    OpenCrm,
    OpenPerson,
)
from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.crm_person import AssignPersons
from wiki.application.crm_urgency import ActionUrgency, Urgency
from wiki.application.ports import Clock, WorkspaceRepository
from wiki.domain.crm import CRM_TYPE
from wiki.domain.model import TYPE_PROPERTY, PageId, PageSummary

STATUS_FIELD = ("Un statut du CRM : TODO, ses étapes (Progress et WaitingFor tant qu'il n'a pas choisi les siennes ; read_crm les donne dans "
                "« statuses »), puis Done et Cancel. Seuls Done et Cancel terminent une action.")


class AiFiche(BaseModel):
    page: str
    title: str


class AiActionPerson(BaseModel):
    page: str = Field(description="La page de la personne : pour read_crm_person.")
    title: str
    company: str = Field(description="Son entreprise au moment où elle a été donnée à l'action (NODATA : sans entreprise).")


class AiActionNote(BaseModel):
    title: str
    page: str | None = Field(None, description="La page de la note si une note du workspace porte ce titre.")


class AiAction(BaseModel):
    page: str = Field(description="La page de l'action : pour update_crm_action.")
    title: str
    status: str = Field(description=STATUS_FIELD)
    date: str = Field(description="AAAA-MM-JJ : à faire (en cours) ou faite (terminée).")
    late_days: int = Field(description="Jours de retard : 0 si elle n'est pas en retard (en cours et datée d'avant aujourd'hui).")
    due_today: bool = Field(description="Vrai si elle est en cours et datée d'aujourd'hui.")
    channel: str
    description: str
    color: str = Field(description="Sa couleur, parmi celles des projets ; vide : sans couleur.")
    tags: list[str] = Field(description="Ses tags : des mots courts, plusieurs par action.")
    notes: list[AiActionNote] = Field(description="Ses notes liées (titres de notes du workspace).")
    persons: list[AiActionPerson] = Field(description="Ses personnes (zéro, une ou plusieurs), chacune avec son entreprise du moment.")


class AiPersonLine(BaseModel):
    page: str
    title: str
    company: str
    function: str
    open_actions: int


class AiCrm(BaseModel):
    workspace: str
    page: str
    title: str
    companies: list[AiFiche]
    people: list[AiPersonLine]
    actions: list[AiAction] = Field(description="Toutes les actions, en cours d'abord, chacune de la plus récente à la plus ancienne.")
    open_actions: int
    statuses: list[str] = Field(description="Les statuts du CRM, dans l'ordre de ses colonnes : TODO, ses étapes, Done, Cancel.")
    today: str = Field(description="AAAA-MM-JJ : le jour d'aujourd'hui, d'après lequel les retards sont comptés.")
    late_actions: int = Field(description="Combien d'actions sont en retard.")
    due_today_actions: int = Field(description="Combien d'actions sont à faire aujourd'hui.")


class AiCareerStep(BaseModel):
    company: str
    start: str
    end: str = Field(description="Vide : elle y est encore.")


class AiPerson(BaseModel):
    workspace: str
    page: str
    title: str
    crm: str
    company: str
    fields: dict[str, str]
    notes: str
    career: list[AiCareerStep]
    actions: list[AiAction]
    same_email: list[AiFiche] = Field(description="Les autres personnes du CRM au même e-mail : doublon possible.")


class AiCompanyPerson(BaseModel):
    page: str
    title: str
    function: str
    actions: list[AiAction] = Field(description="Ses 10 dernières actions (ancien contact : celles faites là).")


class AiCompany(BaseModel):
    workspace: str
    page: str
    title: str
    crm: str
    fields: dict[str, str]
    notes: str
    people: list[AiCompanyPerson]
    former: list[AiCompanyPerson] = Field(description="Les anciens contacts de l'entreprise.")


def _action(entry: ActionEntry, urgency: Urgency) -> AiAction:
    a = entry.action
    return AiAction(
        page=str(entry.id), title=a.title, status=a.status, date=a.date, late_days=urgency.late_days,
        due_today=urgency.due_today, channel=a.channel,
        description=a.description, color=a.color, tags=list(a.tags),
        persons=[AiActionPerson(page=str(p.page.id), title=p.page.title, company=p.company) for p in entry.persons],
        notes=[AiActionNote(title=n.title, page=str(n.page) if n.page else None) for n in entry.notes],
    )


class AiCrmTools:
    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._urgency = ActionUrgency(clock)
        self._create_at_end = CreatePageAtEnd(repository)
        self._open_crm = OpenCrm(repository)
        self._open_person = OpenPerson(repository)
        self._open_company = OpenCompany(repository)
        self._create_company = CreateCompany(repository)
        self._create_person = CreatePerson(repository)
        self._change_company = ChangeCompany(repository)
        self._add_action = AddAction(repository)
        self._change_action = ChangeAction(repository)
        self._assign_persons = AssignPersons(repository)

    def create_crm(self, workspace: str, parent: PageId, title: str, section: str | None) -> PageSummary:
        return self._create_at_end(workspace, parent, title, "", {TYPE_PROPERTY: CRM_TYPE}, section).page

    def read_crm(self, workspace: str, crm: PageId) -> AiCrm:
        view = self._open_crm(workspace, crm)
        actions = [_action(a, self._urgency.of(a.action)) for a in view.actions]
        late, due_today = self._urgency.counts(a.action for a in view.actions)
        return AiCrm(
            workspace=workspace, page=str(crm), title=view.page.title,
            companies=[AiFiche(page=str(c.id), title=c.title) for c in view.companies],
            people=[AiPersonLine(page=str(p.page.id), title=p.page.title, company=p.company, function=p.function,
                                 open_actions=p.open_actions) for p in view.people],
            actions=actions, open_actions=view.open_actions, statuses=list(view.statuses), today=self._urgency.today,
            late_actions=late, due_today_actions=due_today,
        )

    def read_person(self, workspace: str, person: PageId) -> AiPerson:
        view = self._open_person(workspace, person)
        return AiPerson(
            workspace=workspace, page=str(person), title=view.page.title, crm=str(view.crm.id), company=view.company,
            fields=dict(view.fields), notes=view.notes,
            career=[AiCareerStep(company=s.company, start=s.start, end=s.end) for s in view.career],
            actions=[_action(a, self._urgency.of(a.action)) for a in view.actions],
            same_email=[AiFiche(page=str(p.id), title=p.title) for p in view.same_email],
        )

    def read_company(self, workspace: str, company: PageId) -> AiCompany:
        view = self._open_company(workspace, company)

        def person(p) -> AiCompanyPerson:
            return AiCompanyPerson(page=str(p.page.id), title=p.page.title, function=p.function,
                                   actions=[_action(a, self._urgency.of(a.action)) for a in p.actions])

        return AiCompany(
            workspace=workspace, page=str(company), title=view.page.title, crm=str(view.crm.id), fields=dict(view.fields),
            notes=view.notes, people=[person(p) for p in view.people], former=[person(p) for p in view.former],
        )

    def create_company(self, workspace: str, crm: PageId, title: str, fields: Mapping[str, str]) -> PageSummary:
        return self._create_company(workspace, crm, title, fields)

    def create_person(self, workspace: str, crm: PageId, title: str, fields: Mapping[str, str], company: PageId | None) -> PageSummary:
        return self._create_person(workspace, crm, title, fields, company)

    def change_company(self, workspace: str, person: PageId, company: PageId | None, day: str | None) -> str:
        return self._change_company(workspace, person, company, day)

    def add_action(self, workspace: str, crm: PageId, **fields) -> PageSummary:
        given = fields | {"tags": tuple(fields.get("tags", ())), "persons": tuple(fields.get("persons", ())), "notes": tuple(fields.get("notes", ()))}
        return self._add_action(workspace, crm, NewAction(**given))

    def update_action(self, workspace: str, action: PageId, persons: list[PageId] | None = None, **changes) -> str:
        version = self._change_action(workspace, action, **changes)
        if persons is None:
            return version
        return self._assign_persons(workspace, action, persons, version)

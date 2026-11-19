"""Le CRM pour une IA (serveur MCP) : les réponses des outils, et les gestes faits sur la version du moment (une IA
ne suit pas les versions). Une fiche se désigne par sa page ; une action écrite par une IA est signée de sa clé."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date as calendar

from pydantic import BaseModel, Field

from wiki.application.ai_writing import CreatePageAtEnd
from wiki.application.crm import (
    ActionEntry,
    AddAction,
    ChangeCompany,
    CreateCompany,
    CreatePerson,
    OpenCompany,
    OpenCrm,
    OpenPerson,
    UpdateAction,
)
from wiki.application.ports import WorkspaceRepository
from wiki.domain.crm import CRM_TYPE, NotAnAction, action_of, is_action, is_open
from wiki.domain.model import TYPE_PROPERTY, PageId, PageSummary

STATUS_FIELD = "TODO, Progress, WaitingFor (en cours) ; Done, Cancel (terminées)."


class AiFiche(BaseModel):
    page: str
    title: str


class AiAction(BaseModel):
    page: str = Field(description="La page de l'action : pour update_crm_action.")
    title: str
    direction: str = Field(description="IN : vient de la personne vers nous ; OUT : de nous vers elle.")
    status: str = Field(description=STATUS_FIELD)
    date: str = Field(description="AAAA-MM-JJ : à faire (en cours) ou faite (terminée).")
    channel: str
    description: str
    author: str
    company: str = Field(description="L'entreprise de la personne au moment de l'action (NODATA : sans entreprise).")
    person: str | None = Field(None, description="Le nom de sa personne (dans read_crm).")
    person_page: str | None = None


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


def _action(entry: ActionEntry, titles: Mapping[str, str], person: PageSummary | None = None) -> AiAction:
    a = entry.action
    return AiAction(
        page=str(entry.id), title=a.title, direction=a.direction, status=a.status, date=a.date, channel=a.channel,
        description=a.description, author=a.author, company=titles.get(a.company, a.company),
        person=person.title if person else None, person_page=str(person.id) if person else None,
    )


class AiCrmTools:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._create_at_end = CreatePageAtEnd(repository)
        self._open_crm = OpenCrm(repository)
        self._open_person = OpenPerson(repository)
        self._open_company = OpenCompany(repository)
        self._create_company = CreateCompany(repository)
        self._create_person = CreatePerson(repository)
        self._change_company = ChangeCompany(repository)
        self._add_action = AddAction(repository)
        self._update_action = UpdateAction(repository)

    def create_crm(self, workspace: str, parent: PageId, title: str, section: str | None) -> PageSummary:
        return self._create_at_end(workspace, parent, title, "", {TYPE_PROPERTY: CRM_TYPE}, section).page

    def read_crm(self, workspace: str, crm: PageId) -> AiCrm:
        view = self._open_crm(workspace, crm)
        actions = [_action(a, view.company_titles, a.person) for a in view.actions]
        open_by_person = {}
        for a in view.actions:
            if a.person and is_open(a.action.status):
                open_by_person[a.person.id] = open_by_person.get(a.person.id, 0) + 1
        return AiCrm(
            workspace=workspace, page=str(crm), title=view.page.title,
            companies=[AiFiche(page=str(c.id), title=c.title) for c in view.companies],
            people=[AiPersonLine(page=str(p.page.id), title=p.page.title, company=p.company, function=p.function,
                                 open_actions=open_by_person.get(p.page.id, 0)) for p in view.people],
            actions=actions, open_actions=sum(1 for a in view.actions if is_open(a.action.status)),
        )

    def read_person(self, workspace: str, person: PageId) -> AiPerson:
        view = self._open_person(workspace, person)
        return AiPerson(
            workspace=workspace, page=str(person), title=view.page.title, crm=str(view.crm.id), company=view.company,
            fields=dict(view.fields), notes=view.notes,
            career=[AiCareerStep(company=s.company, start=s.start, end=s.end) for s in view.career],
            actions=[_action(a, view.company_titles) for a in view.actions],
            same_email=[AiFiche(page=str(p.id), title=p.title) for p in view.same_email],
        )

    def read_company(self, workspace: str, company: PageId) -> AiCompany:
        view = self._open_company(workspace, company)
        titles = {company.segments[-1]: view.page.title}

        def person(p) -> AiCompanyPerson:
            return AiCompanyPerson(page=str(p.page.id), title=p.page.title, function=p.function,
                                   actions=[_action(a, titles) for a in p.actions])

        return AiCompany(
            workspace=workspace, page=str(company), title=view.page.title, crm=str(view.crm.id), fields=dict(view.fields),
            notes=view.notes, people=[person(p) for p in view.people], former=[person(p) for p in view.former],
        )

    def create_company(self, workspace: str, crm: PageId, title: str, fields: Mapping[str, str]) -> PageSummary:
        return self._create_company(workspace, crm, title, fields)

    def create_person(self, workspace: str, crm: PageId, title: str, fields: Mapping[str, str], company: PageId | None) -> PageSummary:
        return self._create_person(workspace, crm, title, fields, company)

    def change_company(self, workspace: str, person: PageId, company: PageId | None, day: str | None) -> str:
        version = self._repository.get_page(workspace, person).version
        return self._change_company(workspace, person, company, day or calendar.today().isoformat(), version)

    def add_action(self, workspace: str, person: PageId, author: str, **fields) -> PageSummary:
        fields["date"] = fields.get("date") or calendar.today().isoformat()
        return self._add_action(workspace, person, author=author, **fields)

    def update_action(self, workspace: str, action: PageId, **changes) -> str:
        """Seulement ce qui est donné ; le reste de l'action ne change pas."""
        page = self._repository.get_page(workspace, action)
        if not is_action(page):
            raise NotAnAction(f"« {page.title} » n'est pas une action d'un CRM")
        current = action_of(page)
        given = {name: value for name, value in changes.items() if value is not None}
        fields = {name: getattr(current, name) for name in ("direction", "status", "date", "title", "channel", "description")}
        return self._update_action(workspace, action, page.version, **(fields | given))

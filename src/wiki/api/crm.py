"""Routes du CRM (un type de page du wiki) : créer un CRM sous une page, l'ouvrir (ses entreprises, ses personnes, le
Kanban de ses actions) ; créer une entreprise, l'ouvrir ; créer une personne, l'ouvrir, la changer d'entreprise ;
enregistrer les notes d'une fiche ; ajouter une action (une page), la modifier, l'envoyer à la corbeille. Une fiche est
désignée par sa page ; l'entreprise d'une action, par son titre."""

from __future__ import annotations


from fastapi import APIRouter, Response
from pydantic import BaseModel

from wiki.api.errors import parse_page_id
from wiki.api.schemas import BlockOut, ChecklistIO, ChildPageIn, ColumnChangeIn, CommentIO, PageSummaryOut, SavedOut, block_out
from wiki.application.crm import (
    ActionEntry,
    AddAction,
    NewAction,
    ChangeCompany,
    CompanyPerson,
    CompanyView,
    CreateCompany,
    CreateCrm,
    CreatePerson,
    CrmView,
    DeleteAction,
    OpenCompany,
    OpenCrm,
    OpenPerson,
    PersonLine,
    PersonView,
    SaveNotes,
    UpdateAction,
)
from wiki.application.crm_common import ActionNoteLine, ActionPersonLine, ProjectLine, project_id_of
from wiki.application.crm_order import OrderActions
from wiki.application.crm_person import AssignPersons
from wiki.application.crm_steps import ChangeSteps
from wiki.application.crm_tags import ChangeTags
from wiki.application.crm_projects import ChangeProject, CreateProject, DeleteProject
from wiki.application.ports import WorkspaceRepository
from wiki.domain.crm import CHANNELS, PROJECT_COLORS, Action
from wiki.domain.card_body import Checklist


def _id(page_id) -> str | None:
    return str(page_id) if page_id is not None else None


class PersonLineOut(BaseModel):
    id: str
    title: str
    company: str
    company_id: str | None
    function: str
    tags: list[str] = []

    @classmethod
    def of(cls, line: PersonLine) -> PersonLineOut:
        return cls(id=str(line.page.id), title=line.page.title, company=line.company, company_id=_id(line.company_id), function=line.function,
                   tags=list(line.tags))


def _domain_checklists(models: list[ChecklistIO]) -> tuple[Checklist, ...]:
    return tuple(m.to_domain() for m in models)


class ActionPersonOut(BaseModel):
    """Une personne d'une action, avec son entreprise du moment."""

    id: str
    title: str
    company: str  # le titre de son entreprise du moment (ou NODATA)
    company_id: str | None

    @classmethod
    def of(cls, line: ActionPersonLine) -> ActionPersonOut:
        return cls(id=str(line.page.id), title=line.page.title, company=line.company, company_id=_id(line.company_id))


class ActionNoteOut(BaseModel):
    """Une note liée : son titre, et sa page si une note du workspace porte ce titre."""

    title: str
    page: str | None

    @classmethod
    def of(cls, line: ActionNoteLine) -> ActionNoteOut:
        return cls(title=line.title, page=_id(line.page))


class ActionOut(BaseModel):
    """Une action, avec sa page et sa version pour la modifier, et ses personnes."""

    id: str
    version: str
    status: str
    date: str
    title: str
    channel: str
    description: str
    persons: list[ActionPersonOut] = []
    notes: list[ActionNoteOut] = []
    project_id: str | None = None  # la page de son projet ; None : sans projet
    checklists: list[ChecklistIO] = []
    comments: list[CommentIO] = []
    rank: int | None = None  # sa place choisie à la main dans la colonne de son statut ; None : classée par date
    color: str = ""  # une couleur de la palette des projets ; vide : sans couleur
    tags: list[str] = []

    @classmethod
    def of(cls, entry: ActionEntry) -> ActionOut:
        a = entry.action
        return cls(id=str(entry.id), version=entry.version, status=a.status, date=a.date,
                   title=a.title, channel=a.channel, description=a.description,
                   persons=[ActionPersonOut.of(p) for p in entry.persons], notes=[ActionNoteOut.of(n) for n in entry.notes],
                   project_id=str(project_id_of(entry.id, a.project)) if a.project else None,
                   checklists=[ChecklistIO.of(c) for c in a.checklists], comments=[CommentIO.of(c) for c in a.comments], rank=a.rank,
                   color=a.color, tags=list(a.tags))


class ProjectOut(BaseModel):
    id: str
    title: str
    color: str  # vide si le fichier a été modifié à la main
    version: str
    tags: list[str] = []

    @classmethod
    def of(cls, line: ProjectLine) -> ProjectOut:
        return cls(id=str(line.page.id), title=line.page.title, color=line.color, version=line.version, tags=list(line.tags))


class CompanyLineOut(PageSummaryOut):
    """Une entreprise dans la liste du CRM : sa page, son titre et ses tags."""

    tags: list[str] = []


class CrmOut(BaseModel):
    id: str
    title: str
    tags: list[str] = []
    companies: list[CompanyLineOut]
    people: list[PersonLineOut]
    actions: list[ActionOut]
    projects: list[ProjectOut]
    statuses: list[str]  # les colonnes du Kanban du CRM, dans l'ordre
    channels: list[str] = list(CHANNELS)
    colors: list[str] = list(PROJECT_COLORS)  # la palette des projets, par leur nom

    @classmethod
    def of(cls, view: CrmView) -> CrmOut:
        return cls(
            id=str(view.page.id), title=view.page.title, tags=list(view.tags),
            companies=[CompanyLineOut(**PageSummaryOut.of(c).model_dump(), tags=list(view.company_tags.get(str(c.id), ()))) for c in view.companies],
            people=[PersonLineOut.of(p) for p in view.people],
            actions=[ActionOut.of(a) for a in view.actions],
            projects=[ProjectOut.of(p) for p in view.projects], statuses=list(view.statuses),
        )


class CareerStepOut(BaseModel):
    company: str
    company_id: str | None
    start: str
    end: str


class PersonOut(BaseModel):
    id: str
    title: str
    version: str
    crm: PageSummaryOut
    company: str
    company_id: str | None
    fields: dict[str, str]
    notes: str
    notes_blocks: list[BlockOut]
    actions: list[ActionOut]
    career: list[CareerStepOut]
    companies: list[PageSummaryOut]
    same_email: list[PageSummaryOut]
    projects: list[ProjectOut]
    statuses: list[str]  # les colonnes du Kanban du CRM, dans l'ordre
    channels: list[str] = list(CHANNELS)
    crm_people: list[PersonLineOut]  # les personnes du CRM, pour en donner à une action
    tags: list[str] = []

    @classmethod
    def of(cls, view: PersonView) -> PersonOut:
        return cls(
            id=str(view.page.id), title=view.page.title, version=view.version, crm=PageSummaryOut.of(view.crm),
            company=view.company, company_id=_id(view.company_id), fields=dict(view.fields), notes=view.notes,
            notes_blocks=[block_out(b) for b in view.notes_blocks],
            actions=[ActionOut.of(a) for a in view.actions],
            career=[CareerStepOut(company=s.company, company_id=_id(s.company_id), start=s.start, end=s.end) for s in view.career],
            companies=[PageSummaryOut.of(c) for c in view.companies],
            same_email=[PageSummaryOut.of(p) for p in view.same_email], projects=[ProjectOut.of(p) for p in view.projects],
            statuses=list(view.statuses), crm_people=[PersonLineOut.of(p) for p in view.crm_people], tags=list(view.tags),
        )


class CompanyPersonOut(BaseModel):
    id: str
    title: str
    function: str
    total: int
    actions: list[ActionOut]


class CompanyOut(BaseModel):
    id: str
    title: str
    version: str
    crm: PageSummaryOut
    fields: dict[str, str]
    notes: str
    notes_blocks: list[BlockOut]
    people: list[CompanyPersonOut]
    former: list[CompanyPersonOut]
    projects: list[ProjectOut]
    statuses: list[str]  # les colonnes du Kanban du CRM, dans l'ordre
    channels: list[str] = list(CHANNELS)
    crm_people: list[PersonLineOut]  # les personnes du CRM, pour en donner à une action
    tags: list[str] = []

    @classmethod
    def of(cls, view: CompanyView) -> CompanyOut:

        def person(p: CompanyPerson) -> CompanyPersonOut:
            return CompanyPersonOut(id=str(p.page.id), title=p.page.title, function=p.function, total=p.total,
                                    actions=[ActionOut.of(a) for a in p.actions])

        return cls(
            id=str(view.page.id), title=view.page.title, version=view.version, crm=PageSummaryOut.of(view.crm),
            fields=dict(view.fields), notes=view.notes, notes_blocks=[block_out(b) for b in view.notes_blocks],
            people=[person(p) for p in view.people], former=[person(p) for p in view.former],
            projects=[ProjectOut.of(p) for p in view.projects], statuses=list(view.statuses),
            crm_people=[PersonLineOut.of(p) for p in view.crm_people], tags=list(view.tags),
        )


class CompanyIn(BaseModel):
    title: str
    fields: dict[str, str] = {}


class PersonIn(BaseModel):
    title: str
    fields: dict[str, str] = {}
    company: str | None = None  # la page de son entreprise ; sans elle, NODATA


class CareerIn(BaseModel):
    version: str
    company: str | None  # la page de la nouvelle entreprise ; None : NODATA
    date: str


class NewActionIn(BaseModel):
    persons: list[str] = []  # les pages de ses personnes ; aucune : une action sans personne
    notes: list[str] = []  # les titres de ses notes liées
    status: str | None = None  # celui de sa colonne ; TODO par défaut
    date: str
    title: str
    channel: str = ""
    description: str = ""
    project: str | None = None  # la page de son projet ; sans elle, sans projet
    checklists: list[ChecklistIO] = []
    color: str = ""  # une couleur de la palette des projets ; sans elle, sans couleur
    tags: list[str] = []


class ActionIn(BaseModel):
    version: str
    status: str
    date: str
    title: str
    channel: str = ""
    description: str = ""
    project: str | None = None  # la page de son projet ; sans elle (ou None), l'action n'a pas de projet
    checklists: list[ChecklistIO] | None = None  # sans elles, celles de l'action restent
    comments: list[CommentIO] | None = None  # sans eux, ceux de l'action restent
    notes: list[str] = []  # les titres de ses notes liées ; sans eux, aucune
    persons: list[str] | None = None  # les pages de ses personnes, dans l'ordre ; [] : aucune ; sans elles (None), elles ne changent pas
    color: str = ""  # une couleur de la palette des projets ; sans elle, sans couleur
    tags: list[str] = []  # sans eux, sans tag


class StepsIn(BaseModel):
    steps: list[ColumnChangeIn]  # les étapes voulues, dans l'ordre : entre TODO et Done


class OrderIn(BaseModel):
    ids: list[str]  # les actions d'une colonne, dans l'ordre voulu


class ProjectIn(BaseModel):
    title: str
    color: str | None = None  # sans couleur : la première libre


class ProjectChangeIn(BaseModel):
    version: str
    title: str | None = None
    color: str | None = None


class TagsIn(BaseModel):
    version: str
    tags: list[str]  # la liste complète voulue ; vide : aucun tag


class NotesIn(BaseModel):
    version: str
    notes: str


def _fiche_routes(repository: WorkspaceRepository) -> APIRouter:
    """Le CRM, ses entreprises et ses personnes : créer, lire, parcours, notes."""
    router = APIRouter()
    create_crm = CreateCrm(repository)
    open_crm = OpenCrm(repository)
    create_company = CreateCompany(repository)
    open_company = OpenCompany(repository)
    create_person = CreatePerson(repository)
    open_person = OpenPerson(repository)
    change_company = ChangeCompany(repository)

    def company_id(raw: str | None):
        return parse_page_id(raw) if raw else None

    @router.post("/api/workspaces/{workspace}/crms/{page_id:path}", status_code=201)
    def new_crm(workspace: str, page_id: str, body: ChildPageIn) -> PageSummaryOut:
        """Un CRM créé sous la page, à un endroit de celle-ci (son lien y apparaît)."""
        return PageSummaryOut.of(create_crm(workspace, parse_page_id(page_id), body.title, body.position, body.version))

    @router.get("/api/workspaces/{workspace}/crm/{page_id:path}")
    def get_crm(workspace: str, page_id: str) -> CrmOut:
        return CrmOut.of(open_crm(workspace, parse_page_id(page_id)))

    @router.post("/api/workspaces/{workspace}/crm-companies/{page_id:path}", status_code=201)
    def new_company(workspace: str, page_id: str, body: CompanyIn) -> PageSummaryOut:
        return PageSummaryOut.of(create_company(workspace, parse_page_id(page_id), body.title, body.fields))

    @router.get("/api/workspaces/{workspace}/crm-company/{page_id:path}", response_model_exclude_none=True)
    def get_company(workspace: str, page_id: str) -> CompanyOut:
        return CompanyOut.of(open_company(workspace, parse_page_id(page_id)))

    @router.post("/api/workspaces/{workspace}/crm-people/{page_id:path}", status_code=201)
    def new_person(workspace: str, page_id: str, body: PersonIn) -> PageSummaryOut:
        return PageSummaryOut.of(create_person(workspace, parse_page_id(page_id), body.title, body.fields, company_id(body.company)))

    @router.get("/api/workspaces/{workspace}/crm-person/{page_id:path}", response_model_exclude_none=True)
    def get_person(workspace: str, page_id: str) -> PersonOut:
        return PersonOut.of(open_person(workspace, parse_page_id(page_id)))

    @router.put("/api/workspaces/{workspace}/crm-career/{page_id:path}")
    def put_career(workspace: str, page_id: str, body: CareerIn) -> SavedOut:
        """La personne rejoint une entreprise du CRM (ou NODATA) à cette date ; son parcours le garde."""
        return SavedOut(version=change_company(workspace, parse_page_id(page_id), company_id(body.company), body.date, body.version))

    return router


def _page_routes(repository: WorkspaceRepository) -> APIRouter:
    """Ce qui s'enregistre sur la page d'une fiche : ses notes (son texte) et ses tags."""
    router = APIRouter()
    save_notes = SaveNotes(repository)
    change_tags = ChangeTags(repository)

    @router.put("/api/workspaces/{workspace}/crm-notes/{page_id:path}")
    def put_notes(workspace: str, page_id: str, body: NotesIn) -> SavedOut:
        return SavedOut(version=save_notes(workspace, parse_page_id(page_id), body.notes, body.version))

    @router.put("/api/workspaces/{workspace}/crm-tags/{page_id:path}")
    def put_tags(workspace: str, page_id: str, body: TagsIn) -> SavedOut:
        """Les tags du CRM, d'une entreprise, d'une personne ou d'un projet : la liste complète voulue."""
        return SavedOut(version=change_tags(workspace, parse_page_id(page_id), body.tags, body.version))

    return router


def _action_routes(repository: WorkspaceRepository) -> APIRouter:
    """Les actions d'une personne : créer, modifier, envoyer à la corbeille."""
    router = APIRouter()
    add_action = AddAction(repository)
    update_action = UpdateAction(repository)
    delete_action = DeleteAction(repository)
    order_actions = OrderActions(repository)
    assign_persons = AssignPersons(repository)
    change_steps = ChangeSteps(repository)

    @router.post("/api/workspaces/{workspace}/crm-actions/{page_id:path}", status_code=201)
    def new_action(workspace: str, page_id: str, body: NewActionIn) -> PageSummaryOut:
        """Une action du CRM, avec ses personnes : une page du dossier des actions."""
        return PageSummaryOut.of(add_action(
            workspace, parse_page_id(page_id),
            NewAction(body.title, body.date, body.status, body.channel, body.description,
                      parse_page_id(body.project) if body.project else None, tuple(parse_page_id(p) for p in body.persons),
                      _domain_checklists(body.checklists), body.color, tuple(body.tags), tuple(body.notes)),
        ))

    @router.put("/api/workspaces/{workspace}/crm-action/{page_id:path}")
    def put_action(workspace: str, page_id: str, body: ActionIn) -> SavedOut:
        action_id = parse_page_id(page_id)
        version = update_action(
            workspace, action_id, body.version,
            Action(body.status, body.date, body.title, body.channel, body.description,
                   project=parse_page_id(body.project).segments[-1] if body.project else "", color=body.color, tags=tuple(body.tags), notes=tuple(body.notes)),
            None if body.checklists is None else _domain_checklists(body.checklists),
            None if body.comments is None else tuple(c.to_domain() for c in body.comments),
        )
        if body.persons is not None:  # [] : plus de personne ; sans « persons » : les personnes ne changent pas
            version = assign_persons(workspace, action_id, [parse_page_id(p) for p in body.persons], version)
        return SavedOut(version=version)

    @router.put("/api/workspaces/{workspace}/crm-steps/{page_id:path}", status_code=204)
    def put_steps(workspace: str, page_id: str, body: StepsIn) -> Response:
        """Les étapes du CRM (ses colonnes entre TODO et Done), dans l'ordre voulu : une étape renommée garde ses actions, une
        étape retirée renvoie les siennes en TODO."""
        change_steps(workspace, parse_page_id(page_id), [s.to_domain() for s in body.steps])
        return Response(status_code=204)

    @router.put("/api/workspaces/{workspace}/crm-order/{page_id:path}", status_code=204)
    def order(workspace: str, page_id: str, body: OrderIn) -> Response:
        """Classe à la main les actions d'une colonne du Kanban du CRM : rang 1, 2, 3… dans l'ordre donné."""
        order_actions(workspace, parse_page_id(page_id), [parse_page_id(i) for i in body.ids])
        return Response(status_code=204)

    @router.delete("/api/workspaces/{workspace}/crm-action/{page_id:path}", status_code=204)
    def remove_action(workspace: str, page_id: str) -> Response:
        """L'action va à la corbeille, d'où elle se restaure comme une page."""
        delete_action(workspace, parse_page_id(page_id))
        return Response(status_code=204)

    return router


def _project_routes(repository: WorkspaceRepository) -> APIRouter:
    """Les projets du CRM : créer (la couleur est la première libre sans autre choix), renommer et recolorer, supprimer."""
    router = APIRouter()
    create_project = CreateProject(repository)
    change_project = ChangeProject(repository)
    delete_project = DeleteProject(repository)

    @router.post("/api/workspaces/{workspace}/crm-projects/{page_id:path}", status_code=201)
    def new_project(workspace: str, page_id: str, body: ProjectIn) -> PageSummaryOut:
        return PageSummaryOut.of(create_project(workspace, parse_page_id(page_id), body.title, body.color))

    @router.put("/api/workspaces/{workspace}/crm-project/{page_id:path}")
    def put_project(workspace: str, page_id: str, body: ProjectChangeIn) -> SavedOut:
        return SavedOut(version=change_project(workspace, parse_page_id(page_id), body.version, title=body.title, color=body.color))

    @router.delete("/api/workspaces/{workspace}/crm-project/{page_id:path}", status_code=204)
    def remove_project(workspace: str, page_id: str) -> Response:
        """Ses actions passent à « Sans projet » ; le projet va à la corbeille, d'où il se restaure comme une page."""
        delete_project(workspace, parse_page_id(page_id))
        return Response(status_code=204)

    return router


def crm_routes(repository: WorkspaceRepository) -> APIRouter:
    router = APIRouter()
    router.include_router(_fiche_routes(repository))
    router.include_router(_page_routes(repository))
    router.include_router(_action_routes(repository))
    router.include_router(_project_routes(repository))
    return router

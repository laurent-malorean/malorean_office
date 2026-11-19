"""CRM : un type de page du wiki (voir domain/crm.py). Un CRM se crée sous une page, comme une sous-page ; sous lui,
un dossier par sorte de fiche (entreprises, personnes, actions), une page par fiche. Chaque geste n'écrit qu'un
fichier, à condition qu'il n'ait pas changé entre-temps (un dossier qui manque naît avec sa première fiche) ; les
listes (actions d'une personne, personnes d'une entreprise, Kanban du CRM) sont calculées à la lecture, jamais
recopiées. Les fiches se désignent par le nom de leur page, qui ne change pas quand on les renomme.

Un geste qui écrit plusieurs fichiers (supprimer une entreprise) est noté d'abord dans le journal des gestes en
cours, effacé une fois fini ; chaque étape se refait sans dommage : interrompu, il est terminé au lancement suivant
(FinishIntents). Ses écritures, faites d'affilée par le même auteur, forment une seule version de l'historique."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.ports import AlreadyExists, Clock, TrashEntry, WorkspaceRepository
from wiki.application.writing import CreateChildPage
from wiki.domain.crm import (
    ACTION_TYPE,
    ACTIONS_FOLDER,
    COMPANIES_FOLDER,
    COMPANY_FIELDS,
    COMPANY_TYPE,
    CRM_TYPE,
    DEFAULT_STEPS,
    PEOPLE_FOLDER,
    PERSON_FIELDS,
    PERSON_TYPE,
    Action,
    Career,
    NotAPerson,
    action_of,
    action_properties,
    change_company,
    company_of,
    initial_status,
    is_company,
    is_open,
    statuses_of,
    is_person,
    ordered,
    updated,
)
from wiki.domain.card_body import Checklist, Comment, card_body, sign_page_comments
from wiki.domain.model import (
    TYPE_PROPERTY,
    Block,
    PageId,
    PageSummary,
    clean_title,
    page_name,
)

from wiki.application.crm_common import (
    ActionEntry, ProjectLine, action_page, actions_of, clean_fields, company_in, company_page, company_ref, crm_of, crm_page, folder_of, pages_of,
    check_status, crm_statuses, owner_of, person_page, project_id_of, project_in, project_lines, property_of, run_intent, titles_of,
)
from wiki.application.crm_projects import DELETE_PROJECT, delete_project
from wiki.application.crm_steps import CHANGE_STEPS, apply_steps

# Sur la fiche d'une entreprise : les dernières actions de chacune de ses personnes.
LATEST_ACTIONS = 10


@dataclass(frozen=True)
class CrmAction(ActionEntry):
    person: PageSummary | None = None  # sa personne, si elle est encore dans le CRM


@dataclass(frozen=True)
class PersonLine:
    """Une personne dans la liste du CRM."""

    page: PageSummary
    company_id: PageId | None  # None : NODATA
    company: str  # le titre de son entreprise, ou NODATA
    function: str
    open_actions: int = 0  # ses actions en cours


@dataclass(frozen=True)
class CrmView:
    page: PageSummary
    companies: tuple[PageSummary, ...]
    people: tuple[PersonLine, ...]
    actions: tuple[CrmAction, ...]  # celles de toutes ses personnes, en cours d'abord
    company_titles: Mapping[str, str]  # le nom de la page d'une entreprise → son titre
    projects: tuple[ProjectLine, ...] = ()
    statuses: tuple[str, ...] = statuses_of(DEFAULT_STEPS)  # les colonnes de son Kanban, dans l'ordre

    @property
    def open_actions(self) -> int:
        """Les actions en cours de tout le CRM."""
        return sum(is_open(a.action.status) for a in self.actions)


@dataclass(frozen=True)
class CareerStep:
    """Un passage dans une entreprise, pour l'affichage."""

    company_id: PageId | None  # None : l'entreprise n'est plus dans le CRM
    company: str
    start: str
    end: str


@dataclass(frozen=True)
class PersonView:
    page: PageSummary
    version: str
    crm: PageSummary
    company_id: PageId | None
    company: str
    fields: Mapping[str, str]  # ses champs facultatifs (fonction, e-mail…), vides compris
    notes: str
    notes_blocks: tuple[Block, ...]
    actions: tuple[ActionEntry, ...]  # en cours d'abord, puis terminées
    career: tuple[CareerStep, ...] = ()
    companies: tuple[PageSummary, ...] = ()  # celles du CRM, pour en changer
    company_titles: Mapping[str, str] = field(default_factory=dict)
    same_email: tuple[PageSummary, ...] = ()  # les autres personnes du CRM qui ont son e-mail (doublon possible)
    projects: tuple[ProjectLine, ...] = ()  # ceux du CRM, pour le projet d'une action
    statuses: tuple[str, ...] = statuses_of(DEFAULT_STEPS)  # ceux du CRM, pour le statut d'une action


@dataclass(frozen=True)
class CompanyPerson:
    """Une personne sur la fiche d'une entreprise : ses dernières actions (ou, ancien contact, celles faites là)."""

    page: PageSummary
    function: str
    actions: tuple[ActionEntry, ...]
    total: int  # le nombre de ses actions montrées ou non


@dataclass(frozen=True)
class CompanyView:
    page: PageSummary
    version: str
    crm: PageSummary
    fields: Mapping[str, str]
    notes: str
    notes_blocks: tuple[Block, ...]
    people: tuple[CompanyPerson, ...]  # ses personnes, par ordre alphabétique
    former: tuple[CompanyPerson, ...]  # les personnes passées par elle
    projects: tuple[ProjectLine, ...] = ()  # ceux du CRM, pour le projet d'une action
    statuses: tuple[str, ...] = statuses_of(DEFAULT_STEPS)  # ceux du CRM, pour le statut d'une action


class CreateCrm:
    """Crée un CRM sous une page, à un endroit de celle-ci (son lien y apparaît)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._create = CreateChildPage(repository)

    def __call__(self, workspace: str, parent_id: PageId, title: str, position: int, version: str) -> PageSummary:
        return self._create(workspace, parent_id, title, position, version, "", {TYPE_PROPERTY: CRM_TYPE})


class OpenCrm:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, crm_id: PageId) -> CrmView:
        page = crm_page(self._repository, workspace, crm_id)
        companies = pages_of(self._repository, workspace, crm_id, COMPANIES_FOLDER, is_company)
        titles = titles_of(companies)
        people = {p.id.segments[-1]: p for p in pages_of(self._repository, workspace, crm_id, PEOPLE_FOLDER, is_person)}
        actions = ordered(
            CrmAction(a.id, a.version, a.action, people[a.action.person].summary if a.action.person in people else None)
            for a in actions_of(self._repository, workspace, crm_id)
        )
        open_by_person = Counter(a.action.person for a in actions if is_open(a.action.status))
        lines = tuple(
            PersonLine(p.summary, *company_ref(crm_id, company_of(p), titles), property_of(p, "fonction"), open_by_person[name])
            for name, p in people.items()
        )
        return CrmView(page.summary, tuple(c.summary for c in companies), lines, actions, titles, project_lines(self._repository, workspace, crm_id),
                       crm_statuses(self._repository, workspace, crm_id))


class CreateCompany:
    """Crée une entreprise dans le CRM, avec ses champs non vides ; deux entreprises d'un CRM ne portent pas le même
    nom."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, crm_id: PageId, title: str, fields: Mapping[str, str]) -> PageSummary:
        title = clean_title(title)
        crm_page(self._repository, workspace, crm_id)
        properties = {TYPE_PROPERTY: COMPANY_TYPE} | clean_fields(fields, COMPANY_FIELDS)
        company_id = folder_of(self._repository, workspace, crm_id, COMPANIES_FOLDER).child(page_name(title))
        self._repository.create_page(workspace, company_id, title, "", properties)
        return PageSummary(company_id, title)


class OpenCompany:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, company_id: PageId) -> CompanyView:
        page = company_page(self._repository, workspace, company_id)
        crm_id = crm_of(company_id)
        crm = self._repository.get_page(workspace, crm_id)
        name = company_id.segments[-1]
        actions = actions_of(self._repository, workspace, crm_id)
        people, former = [], []
        for person in pages_of(self._repository, workspace, crm_id, PEOPLE_FOLDER, is_person):
            mine = [a for a in actions if a.action.person == person.id.segments[-1]]
            function = property_of(person, "fonction")
            if company_of(person) == name:
                latest = sorted(mine, key=lambda a: a.action.date, reverse=True)
                people.append(CompanyPerson(person.summary, function, tuple(latest[:LATEST_ACTIONS]), len(mine)))
                continue
            career, _ = self._repository.read_typed(workspace, person.id, PERSON_TYPE)
            if any(s.company == name for s in career.stints) or any(a.action.company == name for a in mine):
                here = [a for a in mine if a.action.company == name]
                former.append(CompanyPerson(person.summary, function, ordered(here), len(here)))
        return CompanyView(
            page.summary, page.version, crm.summary, {n: property_of(page, n) for n in COMPANY_FIELDS},
            page.markdown.strip("\n"), page.blocks, tuple(people), tuple(former), project_lines(self._repository, workspace, crm_id),
            crm_statuses(self._repository, workspace, crm_id),
        )


class CreatePerson:
    """Crée une personne dans le CRM, avec ses champs non vides, dans une entreprise (company ; None : NODATA) depuis
    le jour de l'horloge. Deux personnes d'un CRM ne portent pas le même nom (majuscules, accents et ponctuation ne comptent pas)."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(
        self, workspace: str, crm_id: PageId, title: str, fields: Mapping[str, str], company: PageId | None = None,
    ) -> PageSummary:
        title = clean_title(title)
        crm_page(self._repository, workspace, crm_id)
        properties = {TYPE_PROPERTY: PERSON_TYPE} | clean_fields(fields, PERSON_FIELDS)
        career = None
        if company is not None:
            company_in(self._repository, workspace, crm_id, company)
            career = change_company(Career(), company.segments[-1], self._clock.today())
        person_id = folder_of(self._repository, workspace, crm_id, PEOPLE_FOLDER).child(page_name(title))
        self._repository.create_page(workspace, person_id, title, "", properties)
        if career is not None:
            self._repository.write_typed(workspace, person_id, PERSON_TYPE, career, self._repository.get_page(workspace, person_id).version)
        return PageSummary(person_id, title)


class ChangeCompany:
    """La personne rejoint une entreprise du CRM (None : NODATA) le jour day ; son parcours le garde. Ses actions
    passées gardent l'entreprise où elle était."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(
        self, workspace: str, person_id: PageId, company: PageId | None, day: str | None = None, version: str | None = None
    ) -> str:
        """day : aujourd'hui par défaut ; version : celle du moment par défaut (une IA ne suit pas les versions)."""
        page = person_page(self._repository, workspace, person_id)
        if company is not None:
            company_in(self._repository, workspace, crm_of(person_id), company)
        career, _ = self._repository.read_typed(workspace, person_id, PERSON_TYPE)
        changed = change_company(career, company.segments[-1] if company else "", day or self._clock.today())
        return self._repository.write_typed(workspace, person_id, PERSON_TYPE, changed, version or page.version)


class OpenPerson:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, person_id: PageId) -> PersonView:
        page = person_page(self._repository, workspace, person_id)
        crm_id = crm_of(person_id)
        crm = self._repository.get_page(workspace, crm_id)
        companies = pages_of(self._repository, workspace, crm_id, COMPANIES_FOLDER, is_company)
        titles = titles_of(companies)
        mine = [a for a in actions_of(self._repository, workspace, crm_id) if a.action.person == person_id.segments[-1]]
        career, _ = self._repository.read_typed(workspace, person_id, PERSON_TYPE)
        steps = tuple(CareerStep(*company_ref(crm_id, s.company, titles, missing=s.company), s.start, s.end) for s in career.stints)
        email = property_of(page, "email").strip().lower()
        same = tuple(
            p.summary for p in pages_of(self._repository, workspace, crm_id, PEOPLE_FOLDER, is_person)
            if email and p.id != person_id and property_of(p, "email").strip().lower() == email
        )
        return PersonView(
            page.summary, page.version, crm.summary, *company_ref(crm_id, company_of(page), titles),
            {name: property_of(page, name) for name in PERSON_FIELDS}, page.markdown.strip("\n"), page.blocks,
            ordered(mine), steps, tuple(c.summary for c in companies), titles, same,
            project_lines(self._repository, workspace, crm_id), crm_statuses(self._repository, workspace, crm_id),
        )


@dataclass(frozen=True)
class NewAction:
    """Ce qu'on donne d'une action à créer ; l'auteur, l'entreprise et la personne sont fixés par le wiki. date :
    aujourd'hui par défaut ; status : celui de sa naissance (voir initial_status)."""

    direction: str  # IN, OUT, ou vide : sans sens
    title: str
    date: str | None = None
    status: str | None = None
    channel: str = ""
    description: str = ""
    project: PageId | None = None  # la page de son projet ; sans elle, sans projet
    checklists: tuple[Checklist, ...] = ()
    color: str = ""  # une couleur de la palette des projets ; vide : sans couleur
    tags: tuple[str, ...] = ()


class AddAction:
    """Ajoute une action à une personne (ou au CRM lui-même, sans personne) : une page du dossier des actions. Une action IN naît en TODO, une action OUT
    au statut choisi (Done par défaut), une action sans sens au statut choisi (TODO par défaut). Elle est signée author et porte l'entreprise de la personne à ce moment, fixées
    par le wiki. Sa page est nommée d'après sa date et son titre (suivis d'un numéro si le nom est pris)."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(self, workspace: str, person_id: PageId, given: NewAction, author: str = "") -> PageSummary:
        crm_id, page = owner_of(self._repository, workspace, person_id)
        if given.status is not None:
            check_status(self._repository, workspace, crm_id, given.status)
        if given.project is not None:
            project_in(self._repository, workspace, crm_id, given.project)
        action = Action(given.direction, initial_status(given.direction, given.status), given.date or self._clock.today(),
                        given.title, given.channel, given.description, author, company_of(page) if page else "",
                        person_id.segments[-1] if page else "", given.project.segments[-1] if given.project else "", given.checklists,
                        color=given.color, tags=given.tags)
        folder = folder_of(self._repository, workspace, crm_id, ACTIONS_FOLDER)
        name = page_name(f"{action.date} {action.title}")
        for number in range(1, 1000):
            action_id = folder.child(name if number == 1 else f"{name}-{number}")
            try:
                self._repository.create_page(workspace, action_id, action.title, card_body(action.description, action.checklists, action.comments), action_properties(action))
            except AlreadyExists:
                continue
            return PageSummary(action_id, action.title)
        raise AlreadyExists(name)


class UpdateAction:
    """Modifie une action ; son auteur, son entreprise et sa personne ne changent pas."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(self, workspace: str, action_id: PageId, version: str, fields: Action,
                 checklists: tuple[Checklist, ...] | None = None, comments: tuple[Comment, ...] | None = None,
                 author: str = "") -> str:
        """fields : sens, statut, date, titre, canal, description, couleur et tags ; l'auteur, l'entreprise et la personne sont ceux de
        l'action. checklists, comments : les nouveaux ; sans eux (None), ceux de l'action restent. Les commentaires
        sont signés author et datés par le wiki (sign_page_comments)."""
        page = action_page(self._repository, workspace, action_id)
        check_status(self._repository, workspace, crm_of(action_id), fields.status)
        if fields.project:
            project_in(self._repository, workspace, crm_of(action_id), project_id_of(action_id, fields.project))
        current = action_of(page)
        signed = current.comments if comments is None else sign_page_comments(current.comments, comments, author, self._clock.now())
        after = updated(current, replace(fields, checklists=current.checklists if checklists is None else checklists, comments=signed))
        return self._repository.write_typed(workspace, action_id, ACTION_TYPE, after, version)


class ChangeAction:
    """Change d'une action seulement ce qui est donné ; le reste ne change pas. Sur la version du moment : une IA ne
    suit pas les versions. Rend la nouvelle version."""

    _FIELDS = ("direction", "status", "date", "title", "channel", "description", "color", "tags")

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._update = UpdateAction(repository)

    def __call__(self, workspace: str, action_id: PageId, **changes: str | list[str] | None) -> str:
        page = action_page(self._repository, workspace, action_id)
        current = action_of(page)
        given = {name: value for name, value in changes.items() if value is not None}
        fields = {name: getattr(current, name) for name in self._FIELDS}
        return self._update(workspace, action_id, page.version, Action(**(fields | given)))


class DeleteAction:
    """Envoie une action à la corbeille, avec ce qui lui est joint ; elle se restaure comme une page."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, action_id: PageId) -> TrashEntry:
        action_page(self._repository, workspace, action_id)
        return self._repository.trash_page(workspace, action_id)


class DeleteCompany:
    """Envoie une entreprise à la corbeille ; ses personnes passent à NODATA (leur parcours la garde, fermé ce jour-là ;
    leurs actions gardent l'entreprise du moment). La restaurer ne les y rattache pas."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(self, workspace: str, company_id: PageId) -> TrashEntry:
        company_page(self._repository, workspace, company_id)
        intent = {"geste": DELETE_COMPANY, "entreprise": str(company_id), "jour": self._clock.today()}
        return run_intent(self._repository, workspace, intent, _delete_company)


class FinishIntents:
    """Termine les gestes du CRM interrompus (arrêt du wiki) : au lancement, pour chaque workspace."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str) -> None:
        for intent_id, intent in self._repository.pending_intents(workspace):
            if steps := _INTENT_STEPS.get(intent.get("geste", "")):
                steps(self._repository, workspace, intent)
                self._repository.clear_intent(workspace, intent_id)


DELETE_COMPANY = "supprimer-entreprise"


def _delete_company(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str]) -> TrashEntry | None:
    """Les étapes de la suppression d'une entreprise, chacune refaite sans dommage : les personnes encore dedans
    passent à NODATA, puis l'entreprise va à la corbeille si elle n'y est pas déjà."""
    company_id = PageId.parse(intent["entreprise"])
    name, day = company_id.segments[-1], intent["jour"]
    for person in pages_of(repository, workspace, crm_of(company_id), PEOPLE_FOLDER, is_person):
        career, version = repository.read_typed(workspace, person.id, PERSON_TYPE)
        if career.company == name:
            started = max((s.start for s in career.stints if s.company == name and not s.end), default=day)
            repository.write_typed(workspace, person.id, PERSON_TYPE, change_company(career, "", max(day, started)), version)
    if repository.page_exists(workspace, company_id):
        return repository.trash_page(workspace, company_id)
    return None


# Chaque geste interrompu se termine par ses étapes : le nom du geste → ses étapes.
_INTENT_STEPS = {DELETE_COMPANY: _delete_company, DELETE_PROJECT: delete_project, CHANGE_STEPS: apply_steps}


class SaveNotes:
    """Les notes d'une personne ou d'une entreprise : le texte de sa page."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, notes: str, version: str) -> str:
        page = self._repository.get_page(workspace, page_id)
        if not (is_person(page) or is_company(page)):
            raise NotAPerson(f"« {page.title} » n'est ni une personne ni une entreprise d'un CRM")
        return self._repository.write_source(workspace, page_id, notes, version).version



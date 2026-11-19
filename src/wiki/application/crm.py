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
from dataclasses import dataclass, field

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
    FOLDER_TYPE,
    NODATA,
    PEOPLE_FOLDER,
    PERSON_FIELDS,
    PERSON_TYPE,
    Action,
    Career,
    InvalidAction,
    NotACompany,
    NotACrm,
    NotAnAction,
    NotAPerson,
    action_of,
    action_properties,
    change_company,
    company_of,
    initial_status,
    is_action,
    is_company,
    is_crm,
    is_open,
    is_person,
    ordered,
    updated,
)
from wiki.domain.model import (
    TYPE_PROPERTY,
    Block,
    InvalidProperty,
    Page,
    PageId,
    PageSummary,
    clean_title,
    page_name,
)

# Sur la fiche d'une entreprise : les dernières actions de chacune de ses personnes.
LATEST_ACTIONS = 10


@dataclass(frozen=True)
class ActionEntry:
    """Une action avec de quoi la modifier : sa page et sa version."""

    id: PageId
    version: str
    action: Action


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
        page = _crm_page(self._repository, workspace, crm_id)
        companies = _pages_of(self._repository, workspace, crm_id, COMPANIES_FOLDER, is_company)
        titles = _titles(companies)
        people = {p.id.segments[-1]: p for p in _pages_of(self._repository, workspace, crm_id, PEOPLE_FOLDER, is_person)}
        actions = ordered(
            CrmAction(a.id, a.version, a.action, people[a.action.person].summary if a.action.person in people else None)
            for a in _actions(self._repository, workspace, crm_id)
        )
        open_by_person = Counter(a.action.person for a in actions if is_open(a.action.status))
        lines = tuple(
            PersonLine(p.summary, *_company(crm_id, company_of(p), titles), _property(p, "fonction"), open_by_person[name])
            for name, p in people.items()
        )
        return CrmView(page.summary, tuple(c.summary for c in companies), lines, actions, titles)


class CreateCompany:
    """Crée une entreprise dans le CRM, avec ses champs non vides ; deux entreprises d'un CRM ne portent pas le même
    nom."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, crm_id: PageId, title: str, fields: Mapping[str, str]) -> PageSummary:
        title = clean_title(title)
        _crm_page(self._repository, workspace, crm_id)
        properties = {TYPE_PROPERTY: COMPANY_TYPE} | _fields(fields, COMPANY_FIELDS)
        company_id = _folder(self._repository, workspace, crm_id, COMPANIES_FOLDER).child(page_name(title))
        self._repository.create_page(workspace, company_id, title, "", properties)
        return PageSummary(company_id, title)


class OpenCompany:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, company_id: PageId) -> CompanyView:
        page = _company_page(self._repository, workspace, company_id)
        crm_id = _crm_of(company_id)
        crm = self._repository.get_page(workspace, crm_id)
        name = company_id.segments[-1]
        actions = _actions(self._repository, workspace, crm_id)
        people, former = [], []
        for person in _pages_of(self._repository, workspace, crm_id, PEOPLE_FOLDER, is_person):
            mine = [a for a in actions if a.action.person == person.id.segments[-1]]
            function = _property(person, "fonction")
            if company_of(person) == name:
                latest = sorted(mine, key=lambda a: a.action.date, reverse=True)
                people.append(CompanyPerson(person.summary, function, tuple(latest[:LATEST_ACTIONS]), len(mine)))
                continue
            career, _ = self._repository.read_typed(workspace, person.id, PERSON_TYPE)
            if any(s.company == name for s in career.stints) or any(a.action.company == name for a in mine):
                here = [a for a in mine if a.action.company == name]
                former.append(CompanyPerson(person.summary, function, ordered(here), len(here)))
        return CompanyView(
            page.summary, page.version, crm.summary, {n: _property(page, n) for n in COMPANY_FIELDS},
            page.markdown.strip("\n"), page.blocks, tuple(people), tuple(former),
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
        _crm_page(self._repository, workspace, crm_id)
        properties = {TYPE_PROPERTY: PERSON_TYPE} | _fields(fields, PERSON_FIELDS)
        career = None
        if company is not None:
            _company_in(self._repository, workspace, crm_id, company)
            career = change_company(Career(), company.segments[-1], self._clock.today())
        person_id = _folder(self._repository, workspace, crm_id, PEOPLE_FOLDER).child(page_name(title))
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
        page = _person_page(self._repository, workspace, person_id)
        if company is not None:
            _company_in(self._repository, workspace, _crm_of(person_id), company)
        career, _ = self._repository.read_typed(workspace, person_id, PERSON_TYPE)
        changed = change_company(career, company.segments[-1] if company else "", day or self._clock.today())
        return self._repository.write_typed(workspace, person_id, PERSON_TYPE, changed, version or page.version)


class OpenPerson:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, person_id: PageId) -> PersonView:
        page = _person_page(self._repository, workspace, person_id)
        crm_id = _crm_of(person_id)
        crm = self._repository.get_page(workspace, crm_id)
        companies = _pages_of(self._repository, workspace, crm_id, COMPANIES_FOLDER, is_company)
        titles = _titles(companies)
        mine = [a for a in _actions(self._repository, workspace, crm_id) if a.action.person == person_id.segments[-1]]
        career, _ = self._repository.read_typed(workspace, person_id, PERSON_TYPE)
        steps = tuple(CareerStep(*_company(crm_id, s.company, titles, missing=s.company), s.start, s.end) for s in career.stints)
        email = _property(page, "email").strip().lower()
        same = tuple(
            p.summary for p in _pages_of(self._repository, workspace, crm_id, PEOPLE_FOLDER, is_person)
            if email and p.id != person_id and _property(p, "email").strip().lower() == email
        )
        return PersonView(
            page.summary, page.version, crm.summary, *_company(crm_id, company_of(page), titles),
            {name: _property(page, name) for name in PERSON_FIELDS}, page.markdown.strip("\n"), page.blocks,
            ordered(mine), steps, tuple(c.summary for c in companies), titles, same,
        )


@dataclass(frozen=True)
class NewAction:
    """Ce qu'on donne d'une action à créer ; l'auteur, l'entreprise et la personne sont fixés par le wiki. date :
    aujourd'hui par défaut ; status : celui de sa naissance (voir initial_status)."""

    direction: str
    title: str
    date: str | None = None
    status: str | None = None
    channel: str = ""
    description: str = ""


class AddAction:
    """Ajoute une action à une personne : une page du dossier des actions. Une action IN naît en TODO, une action OUT
    au statut choisi (Done par défaut). Elle est signée author et porte l'entreprise de la personne à ce moment, fixées
    par le wiki. Sa page est nommée d'après sa date et son titre (suivis d'un numéro si le nom est pris)."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(self, workspace: str, person_id: PageId, given: NewAction, author: str = "") -> PageSummary:
        page = _person_page(self._repository, workspace, person_id)
        action = Action(given.direction, initial_status(given.direction, given.status), given.date or self._clock.today(),
                        given.title, given.channel, given.description, author, company_of(page), person_id.segments[-1])
        folder = _folder(self._repository, workspace, _crm_of(person_id), ACTIONS_FOLDER)
        name = page_name(f"{action.date} {action.title}")
        for number in range(1, 1000):
            action_id = folder.child(name if number == 1 else f"{name}-{number}")
            try:
                self._repository.create_page(workspace, action_id, action.title, action.description, action_properties(action))
            except AlreadyExists:
                continue
            return PageSummary(action_id, action.title)
        raise AlreadyExists(name)


class UpdateAction:
    """Modifie une action ; son auteur, son entreprise et sa personne ne changent pas."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, action_id: PageId, version: str, fields: Action) -> str:
        """fields : sens, statut, date, titre, canal et description ; l'auteur, l'entreprise et la personne sont ceux de
        l'action."""
        page = self._repository.get_page(workspace, action_id)
        if not is_action(page):
            raise NotAnAction(f"« {page.title} » n'est pas une action d'un CRM")
        after = updated(action_of(page), fields)
        return self._repository.write_typed(workspace, action_id, ACTION_TYPE, after, version)


class ChangeAction:
    """Change d'une action seulement ce qui est donné ; le reste ne change pas. Sur la version du moment : une IA ne
    suit pas les versions. Rend la nouvelle version."""

    _FIELDS = ("direction", "status", "date", "title", "channel", "description")

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._update = UpdateAction(repository)

    def __call__(self, workspace: str, action_id: PageId, **changes: str | None) -> str:
        page = self._repository.get_page(workspace, action_id)
        if not is_action(page):
            raise NotAnAction(f"« {page.title} » n'est pas une action d'un CRM")
        current = action_of(page)
        given = {name: value for name, value in changes.items() if value is not None}
        fields = {name: getattr(current, name) for name in self._FIELDS}
        return self._update(workspace, action_id, page.version, Action(**(fields | given)))


class DeleteAction:
    """Envoie une action à la corbeille, avec ce qui lui est joint ; elle se restaure comme une page."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, action_id: PageId) -> TrashEntry:
        page = self._repository.get_page(workspace, action_id)
        if not is_action(page):
            raise NotAnAction(f"« {page.title} » n'est pas une action d'un CRM")
        return self._repository.trash_page(workspace, action_id)


class DeleteCompany:
    """Envoie une entreprise à la corbeille ; ses personnes passent à NODATA (leur parcours la garde, fermé ce jour-là ;
    leurs actions gardent l'entreprise du moment). La restaurer ne les y rattache pas."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(self, workspace: str, company_id: PageId) -> TrashEntry:
        _company_page(self._repository, workspace, company_id)
        intent = {"geste": DELETE_COMPANY, "entreprise": str(company_id), "jour": self._clock.today()}
        intent_id = self._repository.note_intent(workspace, intent)
        entry = _delete_company(self._repository, workspace, intent)
        self._repository.clear_intent(workspace, intent_id)
        return entry


class FinishIntents:
    """Termine les gestes du CRM interrompus (arrêt du wiki) : au lancement, pour chaque workspace."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str) -> None:
        for intent_id, intent in self._repository.pending_intents(workspace):
            if intent.get("geste") == DELETE_COMPANY:
                _delete_company(self._repository, workspace, intent)
                self._repository.clear_intent(workspace, intent_id)


DELETE_COMPANY = "supprimer-entreprise"


def _delete_company(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str]) -> TrashEntry | None:
    """Les étapes de la suppression d'une entreprise, chacune refaite sans dommage : les personnes encore dedans
    passent à NODATA, puis l'entreprise va à la corbeille si elle n'y est pas déjà."""
    company_id = PageId.parse(intent["entreprise"])
    name, day = company_id.segments[-1], intent["jour"]
    for person in _pages_of(repository, workspace, _crm_of(company_id), PEOPLE_FOLDER, is_person):
        career, version = repository.read_typed(workspace, person.id, PERSON_TYPE)
        if career.company == name:
            started = max((s.start for s in career.stints if s.company == name and not s.end), default=day)
            repository.write_typed(workspace, person.id, PERSON_TYPE, change_company(career, "", max(day, started)), version)
    if repository.page_exists(workspace, company_id):
        return repository.trash_page(workspace, company_id)
    return None


class SaveNotes:
    """Les notes d'une personne ou d'une entreprise : le texte de sa page."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, notes: str, version: str) -> str:
        page = self._repository.get_page(workspace, page_id)
        if not (is_person(page) or is_company(page)):
            raise NotAPerson(f"« {page.title} » n'est ni une personne ni une entreprise d'un CRM")
        return self._repository.write_source(workspace, page_id, notes, version).version


def _crm_of(page_id: PageId) -> PageId:
    """Le CRM d'une fiche : la page au-dessus de son dossier."""
    return page_id.parent.parent


def _fields(fields: Mapping[str, str], allowed: tuple[str, ...]) -> dict[str, str]:
    unknown = set(fields) - set(allowed)
    if unknown:
        raise InvalidProperty(f"champ inconnu : {', '.join(sorted(unknown))}")
    return {name: " ".join(value.split()) for name, value in fields.items() if value.strip()}


def _titles(companies: list[Page]) -> dict[str, str]:
    return {c.id.segments[-1]: c.title for c in companies}


def _company(crm_id: PageId, name: str, titles: Mapping[str, str], missing: str = NODATA) -> tuple[PageId | None, str]:
    """(la page, le titre) d'une entreprise d'après le nom de sa page ; (None, missing) si elle n'est pas (plus) là."""
    if name in titles:
        return crm_id.child(COMPANIES_FOLDER[0]).child(name), titles[name]
    return None, missing


def _company_in(repository: WorkspaceRepository, workspace: str, crm_id: PageId, company_id: PageId) -> None:
    """Une entreprise de ce CRM, sinon NotACompany."""
    if company_id.parent != crm_id.child(COMPANIES_FOLDER[0]) or not repository.page_exists(workspace, company_id):
        raise NotACompany(f"« {company_id.segments[-1]} » n'est pas une entreprise de ce CRM")
    _company_page(repository, workspace, company_id)


def _folder(repository: WorkspaceRepository, workspace: str, crm_id: PageId, folder: tuple[str, str]) -> PageId:
    """Le dossier du CRM, créé s'il manque (avec la fiche qui en a besoin la première)."""
    name, title = folder
    folder_id = crm_id.child(name)
    if not repository.page_exists(workspace, folder_id):
        try:
            repository.create_page(workspace, folder_id, title, "", {TYPE_PROPERTY: FOLDER_TYPE})
        except AlreadyExists:
            pass  # créé entre-temps par un autre geste
    return folder_id


def _pages_of(repository: WorkspaceRepository, workspace: str, crm_id: PageId, folder: tuple[str, str], kind) -> list[Page]:
    folder_id = crm_id.child(folder[0])
    if not repository.page_exists(workspace, folder_id):
        return []
    pages = (repository.get_page(workspace, child.id) for child in repository.list_children(workspace, folder_id))
    return [page for page in pages if kind(page)]


def _actions(repository: WorkspaceRepository, workspace: str, crm_id: PageId) -> list[ActionEntry]:
    """Les actions du CRM ; une action rendue illisible à la main (statut inconnu…) est laissée de côté."""
    entries = []
    for page in _pages_of(repository, workspace, crm_id, ACTIONS_FOLDER, is_action):
        try:
            entries.append(ActionEntry(page.id, page.version, action_of(page)))
        except InvalidAction:
            continue
    return entries


def _property(page: Page, name: str) -> str:
    return next((p.value for p in page.properties if p.name == name), "")


def _crm_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_crm(page):
        raise NotACrm(f"« {page.title} » n'est pas un CRM")
    return page


def _person_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_person(page):
        raise NotAPerson(f"« {page.title} » n'est pas une personne d'un CRM")
    return page


def _company_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_company(page):
        raise NotACompany(f"« {page.title} » n'est pas une entreprise d'un CRM")
    return page

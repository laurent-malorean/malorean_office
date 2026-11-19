"""CRM : un type de page du wiki (voir domain/crm.py). Un CRM se crée sous une page, comme une sous-page ; sous lui,
un dossier par sorte de fiche (personnes, actions), une page par fiche. Chaque geste n'écrit qu'un fichier, à
condition qu'il n'ait pas changé entre-temps (un dossier qui manque naît avec sa première fiche) ; les listes (actions
d'une personne, personnes et Kanban du CRM) sont calculées à la lecture, jamais recopiées."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from wiki.application.ports import AlreadyExists, TrashEntry, WorkspaceRepository
from wiki.application.writing import CreateChildPage
from wiki.domain.crm import (
    ACTION_TYPE,
    ACTIONS_FOLDER,
    CRM_TYPE,
    FOLDER_TYPE,
    PEOPLE_FOLDER,
    PERSON_FIELDS,
    PERSON_TYPE,
    Action,
    InvalidAction,
    NotACrm,
    NotAnAction,
    NotAPerson,
    action_of,
    action_properties,
    company_of,
    initial_status,
    is_action,
    is_crm,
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
    company: str
    function: str
    latest: Action | None  # sa dernière action (la plus récente), s'il y en a


@dataclass(frozen=True)
class CrmView:
    page: PageSummary
    people: tuple[PersonLine, ...]
    actions: tuple[CrmAction, ...]  # celles de toutes ses personnes, en cours d'abord


@dataclass(frozen=True)
class PersonView:
    page: PageSummary
    version: str
    crm: PageSummary
    company: str
    fields: Mapping[str, str]  # ses champs facultatifs (fonction, e-mail…), vides compris
    notes: str
    notes_blocks: tuple[Block, ...]
    actions: tuple[ActionEntry, ...]  # en cours d'abord, puis terminées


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
        people = {p.id.segments[-1]: p for p in _pages_of(self._repository, workspace, crm_id, PEOPLE_FOLDER, is_person)}
        actions = ordered(
            CrmAction(a.id, a.version, a.action, people[a.action.person].summary if a.action.person in people else None)
            for a in _actions(self._repository, workspace, crm_id)
        )
        lines = []
        for name, person in people.items():
            mine = [a.action for a in actions if a.action.person == name]
            latest = max(mine, key=lambda a: a.date, default=None)
            lines.append(PersonLine(person.summary, company_of(person), _property(person, "fonction"), latest))
        return CrmView(page.summary, tuple(lines), actions)


class CreatePerson:
    """Crée une personne dans le CRM, avec ses champs non vides. Deux personnes d'un CRM ne portent pas le même nom
    (majuscules, accents et ponctuation ne comptent pas)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, crm_id: PageId, title: str, fields: Mapping[str, str]) -> PageSummary:
        title = clean_title(title)
        _crm_page(self._repository, workspace, crm_id)
        unknown = set(fields) - set(PERSON_FIELDS)
        if unknown:
            raise InvalidProperty(f"champ inconnu : {', '.join(sorted(unknown))}")
        properties = {TYPE_PROPERTY: PERSON_TYPE}
        properties |= {name: " ".join(value.split()) for name, value in fields.items() if value.strip()}
        person_id = _folder(self._repository, workspace, crm_id, PEOPLE_FOLDER).child(page_name(title))
        self._repository.create_page(workspace, person_id, title, "", properties)
        return PageSummary(person_id, title)


class OpenPerson:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, person_id: PageId) -> PersonView:
        page = _person_page(self._repository, workspace, person_id)
        crm_id = _crm_of(person_id)
        crm = self._repository.get_page(workspace, crm_id)
        mine = [a for a in _actions(self._repository, workspace, crm_id) if a.action.person == person_id.segments[-1]]
        return PersonView(
            page.summary, page.version, crm.summary, company_of(page),
            {name: _property(page, name) for name in PERSON_FIELDS}, page.markdown.strip("\n"), page.blocks, ordered(mine),
        )


class AddAction:
    """Ajoute une action à une personne : une page du dossier des actions. Une action IN naît en TODO, une action OUT
    au statut choisi (Done par défaut). Elle est signée author et porte l'entreprise de la personne à ce moment, fixées
    par le wiki. Sa page est nommée d'après sa date et son titre (suivis d'un numéro si le nom est pris)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(
        self, workspace: str, person_id: PageId, *, direction: str, date: str, title: str, status: str | None = None,
        channel: str = "", description: str = "", author: str = "",
    ) -> PageSummary:
        page = _person_page(self._repository, workspace, person_id)
        action = Action(direction, initial_status(direction, status), date, title, channel, description, author,
                        company_of(page), person_id.segments[-1])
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

    def __call__(
        self, workspace: str, action_id: PageId, version: str, *, direction: str, status: str, date: str, title: str,
        channel: str = "", description: str = "",
    ) -> str:
        page = self._repository.get_page(workspace, action_id)
        if not is_action(page):
            raise NotAnAction(f"« {page.title} » n'est pas une action d'un CRM")
        after = updated(action_of(page), Action(direction, status, date, title, channel, description))
        return self._repository.write_typed(workspace, action_id, ACTION_TYPE, after, version)


class DeleteAction:
    """Envoie une action à la corbeille, avec ce qui lui est joint ; elle se restaure comme une page."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, action_id: PageId) -> TrashEntry:
        page = self._repository.get_page(workspace, action_id)
        if not is_action(page):
            raise NotAnAction(f"« {page.title} » n'est pas une action d'un CRM")
        return self._repository.trash_page(workspace, action_id)


class SaveNotes:
    """Les notes d'une personne : le texte de sa page."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, person_id: PageId, notes: str, version: str) -> str:
        _person_page(self._repository, workspace, person_id)
        return self._repository.write_source(workspace, person_id, notes, version).version


def _crm_of(page_id: PageId) -> PageId:
    """Le CRM d'une fiche : la page au-dessus de son dossier."""
    return page_id.parent.parent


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

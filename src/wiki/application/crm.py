"""CRM : un type de page du wiki (voir domain/crm.py). Un CRM se crée sous une page, comme une sous-page ; ses personnes
sont rangées sous lui. Chaque geste sur une personne (ses actions, ses notes) n'écrit que son fichier, à condition
qu'il n'ait pas changé entre-temps ; les listes du CRM sont calculées à la lecture, jamais recopiées."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from wiki.application.ports import WorkspaceRepository
from wiki.application.writing import CreateChildPage
from wiki.domain.crm import (
    CRM_TYPE,
    PERSON_FIELDS,
    PERSON_TYPE,
    Action,
    NotACrm,
    NotAPerson,
    Person,
    add_action,
    company_of,
    delete_action,
    initial_status,
    is_crm,
    is_person,
    update_action,
)
from wiki.domain.model import (
    TYPE_PROPERTY,
    Block,
    InvalidProperty,
    Page,
    PageId,
    PageSummary,
    clean_title,
    page_links,
    page_name,
)


@dataclass(frozen=True)
class PersonLine:
    """Une personne dans la liste du CRM."""

    page: PageSummary
    company: str
    function: str
    latest: Action | None  # sa dernière action (la plus récente), s'il y en a


@dataclass(frozen=True)
class CrmAction:
    """Une action dans le Kanban du CRM, avec de quoi la modifier : sa personne, la version de sa fiche et sa place."""

    person: PageSummary
    version: str
    index: int
    action: Action


@dataclass(frozen=True)
class CrmView:
    page: PageSummary
    people: tuple[PersonLine, ...]
    actions: tuple[CrmAction, ...] = ()  # celles de toutes ses personnes


@dataclass(frozen=True)
class PersonView:
    page: PageSummary
    version: str
    crm: PageSummary
    company: str
    fields: Mapping[str, str]  # ses champs facultatifs (fonction, e-mail…), vides compris
    person: Person
    notes_blocks: tuple[Block, ...] = ()
    # La description de chaque action qui en a une, en blocs, par sa place.
    descriptions: Mapping[int, tuple[Block, ...]] = field(default_factory=dict)
    missing_pages: frozenset[PageId] = frozenset()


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
        people, actions = [], []
        for child in self._repository.list_children(workspace, crm_id):
            person_page = self._repository.get_page(workspace, child.id)
            if not is_person(person_page):
                continue
            person, version = self._repository.read_typed(workspace, child.id, PERSON_TYPE)
            latest = max(person.actions, key=lambda a: a.date, default=None)
            people.append(PersonLine(child, company_of(person_page), _property(person_page, "fonction"), latest))
            actions += [CrmAction(child, version, i, action) for i, action in enumerate(person.actions)]
        return CrmView(page.summary, tuple(people), tuple(actions))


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
        person_id = crm_id.child(page_name(title))
        self._repository.create_page(workspace, person_id, title, self._repository.typed_text(PERSON_TYPE, Person()), properties)
        return PageSummary(person_id, title)


class OpenPerson:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, person_id: PageId) -> PersonView:
        page = _person_page(self._repository, workspace, person_id)
        person, version = self._repository.read_typed(workspace, person_id, PERSON_TYPE)
        crm = self._repository.get_page(workspace, person_id.parent)
        notes = self._repository.blocks_of(workspace, person_id, person.notes) if person.notes else ()
        descriptions = {
            i: self._repository.blocks_of(workspace, person_id, action.description)
            for i, action in enumerate(person.actions)
            if action.description
        }
        linked = set(page_links(notes)) | {t for blocks in descriptions.values() for t in page_links(blocks)}
        missing = frozenset(t for t in linked if not self._repository.page_exists(workspace, t))
        return PersonView(
            page.summary, version, crm.summary, company_of(page),
            {name: _property(page, name) for name in PERSON_FIELDS}, person, notes, descriptions, missing,
        )


class _PersonChange:
    """Un geste sur une personne : son contenu relu, changé, réécrit en une fois si la page n'a pas changé entre-temps."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def _change(self, workspace: str, person_id: PageId, version: str, change) -> str:
        page = _person_page(self._repository, workspace, person_id)
        person, _ = self._repository.read_typed(workspace, person_id, PERSON_TYPE)
        changed = change(page, person)
        return self._repository.write_typed(workspace, person_id, PERSON_TYPE, changed, version)


class AddAction(_PersonChange):
    """Ajoute une action : une action IN naît en TODO, une action OUT au statut choisi (Done par défaut). Elle est
    signée author et porte l'entreprise de la personne à ce moment, fixées par le wiki."""

    def __call__(
        self, workspace: str, person_id: PageId, version: str, *, direction: str, date: str, title: str,
        status: str | None = None, channel: str = "", description: str = "", author: str = "",
    ) -> str:
        def change(page: Page, person: Person) -> Person:
            action = Action(direction, initial_status(direction, status), date, title, channel, description, author,
                            company_of(page))
            return add_action(person, action)

        return self._change(workspace, person_id, version, change)


class UpdateAction(_PersonChange):
    """Modifie l'action à cette place (dans l'ordre d'affichage) ; son auteur et son entreprise ne changent pas."""

    def __call__(
        self, workspace: str, person_id: PageId, index: int, version: str, *, direction: str, status: str, date: str,
        title: str, channel: str = "", description: str = "",
    ) -> str:
        action = Action(direction, status, date, title, channel, description)
        return self._change(workspace, person_id, version, lambda page, person: update_action(person, index, action))


class DeleteAction(_PersonChange):
    def __call__(self, workspace: str, person_id: PageId, index: int, version: str) -> str:
        return self._change(workspace, person_id, version, lambda page, person: delete_action(person, index))


class SaveNotes(_PersonChange):
    def __call__(self, workspace: str, person_id: PageId, notes: str, version: str) -> str:
        return self._change(workspace, person_id, version, lambda page, person: Person(notes, person.actions))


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

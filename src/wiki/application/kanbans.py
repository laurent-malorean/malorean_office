"""Kanban : un type de page du wiki (voir domain/kanban.py). Un tableau se crée sous une page, comme une sous-page, avec trois
colonnes ; chaque carte est une page à elle, sous lui. Chaque geste n'écrit que la carte touchée (et le rang de ses voisines quand
on la place), à condition qu'elle n'ait pas changé entre-temps ; le tableau est calculé à la lecture.

Changer les colonnes touche plusieurs fichiers (les cartes d'une colonne renommée, celles d'une colonne supprimée) : le geste est
noté, puis terminé au lancement suivant s'il est interrompu (intents.py). Un ancien tableau, tout entier dans le texte de sa
page, est rangé en pages, une par carte, à sa première ouverture : un geste noté lui aussi."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from wiki.application.card_pages import create_numbered_page, order_pages
from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.intent_log import run_intent
from wiki.application.ports import Clock, PageNotFound, TrashEntry, WorkspaceRepository
from wiki.application.writing import CreateChildPage
from wiki.domain.board_columns import ColumnChange, column_plan
from wiki.domain.card_body import InvalidCard, sign_page_comments
from wiki.domain.kanban import (
    CARD_TYPE, COLUMNS_PROPERTY, KANBAN_TYPE, Board, Card, Column, InvalidBoard, NotABoard, NotACard, board_of, card_of,
    card_properties, card_text, changed_card, check_columns, is_card, is_kanban,
)
from wiki.domain.model import TYPE_PROPERTY, Block, Page, PageId, PageSummary, page_links, page_name

CHANGE_COLUMNS = "changer-colonnes"
ARRANGE_BOARD = "ranger-tableau"
# Ce qu'on change d'une carte dans sa fenêtre (sa colonne et son rang changent quand on la place).
CARD_FIELDS = ("title", "description", "checklists", "comments", "color", "due", "tags")


@dataclass(frozen=True)
class CardEntry:
    """Une carte avec de quoi la modifier : sa page et sa version."""

    id: PageId
    version: str
    card: Card


@dataclass(frozen=True)
class BoardView:
    page: PageSummary
    version: str
    board: Board  # ses colonnes, chacune avec ses cartes (des CardEntry) dans l'ordre
    # La description de chaque carte qui en a une, en blocs, par page de carte.
    descriptions: Mapping[PageId, tuple[Block, ...]] = field(default_factory=dict)
    # Les pages absentes vers lesquelles mènent des liens des descriptions.
    missing_pages: frozenset[PageId] = frozenset()


class CreateBoard:
    """Crée un tableau sous une page, à un endroit de celle-ci (son lien y apparaît) : sans colonnes écrites, il a les trois
    d'un tableau neuf."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._create = CreateChildPage(repository)

    def __call__(self, workspace: str, parent_id: PageId, title: str, position: int, version: str) -> PageSummary:
        return self._create(workspace, parent_id, title, position, version, "", {TYPE_PROPERTY: KANBAN_TYPE})


class OpenBoard:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, board_id: PageId) -> BoardView:
        page, columns = _columns(self._repository, workspace, board_id)
        board = board_of(columns, cards_of(self._repository, workspace, board_id), card_of=lambda entry: entry.card)
        descriptions = {
            entry.id: self._repository.blocks_of(workspace, entry.id, entry.card.description)
            for column in board.columns for entry in column.cards if entry.card.description
        }
        linked = {target for blocks in descriptions.values() for target in page_links(blocks)}
        missing = frozenset(t for t in linked if not self._repository.page_exists(workspace, t))
        return BoardView(page.summary, page.version, board, descriptions, missing)


class AddCard:
    """Ajoute une carte à la fin d'une colonne du tableau : une page sous lui, nommée d'après son titre (suivi d'un numéro si
    le nom est pris), avec les champs donnés (description, couleur, échéance, tags), en une écriture."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, board_id: PageId, column: str, title: str, fields: Mapping[str, Any] | None = None) -> CardEntry:
        _, columns = _columns(self._repository, workspace, board_id)
        _check_column(columns, column)
        last = max((e.card.rank or 0 for e in cards_of(self._repository, workspace, board_id) if e.card.column == column), default=0)
        given = {name: _field(name, value) for name, value in (fields or {}).items() if name in ("description", "color", "due", "tags")}
        card = Card(title, column=column, rank=last + 1, **given)
        card_id = create_numbered_page(self._repository, workspace, board_id, page_name(card.title), card.title, card_text(card),
                                       card_properties(card))
        return CardEntry(card_id, self._repository.get_page(workspace, card_id).version, card)


class ChangeCard:
    """Change les champs d'une carte donnés dans changes (titre, description, checklists, commentaires, couleur, échéance, tags) ;
    sa colonne et son rang restent. version : celle que l'on a modifiée (sinon : la sienne du moment, pour une IA). Les nouveaux
    commentaires sont signés author et datés par le wiki ; ceux des autres ne changent pas (ForeignComment)."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(self, workspace: str, card_id: PageId, changes: Mapping[str, Any], version: str | None = None,
                 author: str = "") -> str:
        page = card_page(self._repository, workspace, card_id)
        if unknown := set(changes) - set(CARD_FIELDS):
            raise InvalidBoard(f"champ inconnu : {', '.join(sorted(unknown))}")
        before = card_of(page)
        after = changed_card(before, replace(before, **{name: _field(name, value) for name, value in changes.items()}))
        if "comments" in changes:
            after = replace(after, comments=sign_page_comments(before.comments, after.comments, author, self._clock.now()))
        return self._repository.write_typed(workspace, card_id, CARD_TYPE, after, page.version if version is None else version)


class OrderCards:
    """Place les cartes données dans cette colonne, dans cet ordre (rang 1, 2, 3…) : celles de la colonne où l'on vient de
    lâcher une carte. Seules les cartes dont la place change sont réécrites. Tout est vérifié avant d'écrire : NotACard si l'une
    n'est pas une carte du tableau, et aucune n'est alors placée. Rend la nouvelle version de chaque carte réécrite."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, board_id: PageId, column: str, card_ids: Sequence[PageId]) -> dict[PageId, str]:
        _, columns = _columns(self._repository, workspace, board_id)
        _check_column(columns, column)
        pages = [card_page(self._repository, workspace, card_id) for card_id in card_ids]
        if any(page.id.parent != board_id for page in pages):
            raise NotACard("une carte d'un autre tableau ne se place pas ici")
        entries = [(page.id, page.version, card_of(page)) for page in pages]
        return order_pages(self._repository, workspace, CARD_TYPE, entries, lambda card, rank: replace(card, column=column, rank=rank))


class MoveCard:
    """Déplace une carte dans une colonne de son tableau, à la place position (1 : en haut ; sans elle, en dernier) : les cartes
    de la colonne sont placées dans ce nouvel ordre (OrderCards)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._order = OrderCards(repository)

    def __call__(self, workspace: str, card_id: PageId, column: str, position: int | None = None) -> dict[PageId, str]:
        board_id = card_page(self._repository, workspace, card_id).id.parent
        _, columns = _columns(self._repository, workspace, board_id)
        _check_column(columns, column)
        board = board_of(columns, cards_of(self._repository, workspace, board_id), card_of=lambda entry: entry.card)
        others = [e.id for e in board.columns[columns.index(column)].cards if e.id != card_id]
        place = len(others) if position is None else min(max(position, 1) - 1, len(others))
        return self._order(workspace, board_id, column, [*others[:place], card_id, *others[place:]])


class DeleteCard:
    """Envoie une carte à la corbeille (avec ses pièces jointes) ; elle se restaure comme une page."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, card_id: PageId) -> TrashEntry:
        card_page(self._repository, workspace, card_id)
        return self._repository.trash_page(workspace, card_id)


class ChangeColumns:
    """Donne au tableau la liste de colonnes voulue, dans cet ordre. Une colonne renommée garde ses cartes (et leur place) ; une
    colonne supprimée envoie les siennes à la corbeille. InvalidBoard, sans rien changer, si la liste est mauvaise."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, board_id: PageId, changes: Sequence[ColumnChange]) -> None:
        _, columns = _columns(self._repository, workspace, board_id)
        names = check_columns([change.name for change in changes])
        plan = column_plan(columns, changes, names, InvalidBoard)
        intent = {"geste": CHANGE_COLUMNS, "tableau": str(board_id), "colonnes": json.dumps(list(plan.names)),
                  "renommees": json.dumps(plan.renames), "supprimees": json.dumps(list(plan.removed))}
        run_intent(self._repository, workspace, intent, apply_columns)


def apply_columns(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str]) -> None:
    """Les étapes du changement, chacune refaite sans dommage : les cartes des colonnes renommées prennent le nouveau nom, celles
    des colonnes supprimées vont à la corbeille, puis la liste des colonnes est écrite sur la page du tableau."""
    board_id = PageId.parse(intent["tableau"])
    renames, removed = json.loads(intent["renommees"]), set(json.loads(intent["supprimees"]))
    for entry in cards_of(repository, workspace, board_id):
        if entry.card.column in renames:
            repository.write_typed(workspace, entry.id, CARD_TYPE, replace(entry.card, column=renames[entry.card.column]), entry.version)
        elif entry.card.column in removed:
            repository.trash_page(workspace, entry.id)
    _write_columns(repository, workspace, board_id, json.loads(intent["colonnes"]))


# --- Un ancien tableau, tout entier dans le texte de sa page ---


def arrange_board(repository: WorkspaceRepository, workspace: str, intent: Mapping[str, str]) -> None:
    """Les étapes du rangement d'un ancien tableau, chacune refaite sans dommage : une page par carte, nommée d'après son titre
    (les noms se donnent dans l'ordre du tableau, une page déjà créée n'est pas refaite), puis les colonnes écrites sur la page du
    tableau, qui perd son ancien texte."""
    board_id = PageId.parse(intent["tableau"])
    board, _ = repository.read_typed(workspace, board_id, KANBAN_TYPE)
    taken: set[str] = set()
    for column in board.columns:
        for card in column.cards:
            name = _free_name(page_name(card.title), taken)
            if not repository.page_exists(workspace, board_id.child(name)):
                repository.create_page(workspace, board_id.child(name), card.title, card_text(card), card_properties(card))
    _write_columns(repository, workspace, board_id, [column.title for column in board.columns])


def _free_name(name: str, taken: set[str]) -> str:
    free = next(candidate for number in range(1, 1000) if (candidate := name if number == 1 else f"{name}-{number}") not in taken)
    taken.add(free)
    return free


# --- Ce que les cas d'usage du Kanban ont en commun ---


def _columns(repository: WorkspaceRepository, workspace: str, board_id: PageId) -> tuple[Page, tuple[str, ...]]:
    """La page du tableau et ses colonnes ; un ancien tableau qui a encore ses cartes dans son texte est d'abord rangé."""
    page = board_page(repository, workspace, board_id)
    board, _ = repository.read_typed(workspace, board_id, KANBAN_TYPE)
    if not any(p.name == COLUMNS_PROPERTY for p in page.properties) and any(column.cards for column in board.columns):
        run_intent(repository, workspace, {"geste": ARRANGE_BOARD, "tableau": str(board_id)}, arrange_board)
        page = board_page(repository, workspace, board_id)
    return page, tuple(column.title for column in board.columns)


def _write_columns(repository: WorkspaceRepository, workspace: str, board_id: PageId, names: Sequence[str]) -> None:
    _, version = repository.read_typed(workspace, board_id, KANBAN_TYPE)
    repository.write_typed(workspace, board_id, KANBAN_TYPE, Board(tuple(Column(name) for name in names)), version)


def _check_column(columns: tuple[str, ...], column: str) -> None:
    if column not in columns:
        raise InvalidBoard(f"« {column} » n'est pas une colonne de ce tableau (au choix : {', '.join(columns)})")


def _field(name: str, value: Any) -> Any:
    return tuple(value) if name in ("checklists", "comments", "tags") else value


def cards_of(repository: WorkspaceRepository, workspace: str, board_id: PageId) -> list[CardEntry]:
    """Les cartes du tableau, dans l'ordre de leurs pages ; une carte rendue illisible à la main, ou supprimée pendant la lecture,
    est laissée de côté."""
    entries = []
    for child in repository.list_children(workspace, board_id):
        try:
            page = repository.get_page(workspace, child.id)
        except PageNotFound:  # supprimée pendant la lecture
            continue
        if is_card(page):
            try:
                entries.append(CardEntry(page.id, page.version, card_of(page)))
            except InvalidCard:
                continue
    return entries


def board_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_kanban(page):
        raise NotABoard(f"« {page.title} » n'est pas un tableau Kanban")
    return page


def card_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_card(page):
        raise NotACard(f"« {page.title} » n'est pas une carte d'un tableau Kanban")
    return page

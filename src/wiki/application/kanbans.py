"""Kanban : un type de page du wiki (voir domain/kanban.py). Un tableau se crée sous une page, comme une sous-page,
avec trois colonnes ; il s'ouvre et s'enregistre entier."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from wiki.application.ports import Clock, WorkspaceRepository
from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.writing import CreateChildPage
from wiki.domain.kanban import KANBAN_TYPE, Board, NotABoard, is_kanban, new_board, sign_comments
from wiki.domain.model import TYPE_PROPERTY, Block, Page, PageId, PageSummary, page_links


@dataclass(frozen=True)
class BoardView:
    page: PageSummary
    version: str
    board: Board
    # La description de chaque carte qui en a une, en blocs, par (colonne, carte).
    descriptions: Mapping[tuple[int, int], tuple[Block, ...]] = field(default_factory=dict)
    # Les pages absentes vers lesquelles mènent des liens des descriptions.
    missing_pages: frozenset[PageId] = frozenset()


class CreateBoard:
    """Crée un tableau sous une page, à un endroit de celle-ci (son lien y apparaît), avec ses trois colonnes : écrites
    en même temps que la page, jamais de tableau vide si le wiki s'arrête entre-temps."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository
        self._create = CreateChildPage(repository)

    def __call__(self, workspace: str, parent_id: PageId, title: str, position: int, version: str) -> PageSummary:
        board = self._repository.typed_text(KANBAN_TYPE, new_board())
        return self._create(workspace, parent_id, title, position, version, board, {TYPE_PROPERTY: KANBAN_TYPE})


class OpenBoard:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> BoardView:
        page = _board_page(self._repository, workspace, page_id)
        board, version = self._repository.read_typed(workspace, page_id, KANBAN_TYPE)
        descriptions = {
            (i, j): self._repository.blocks_of(workspace, page_id, card.description)
            for i, column in enumerate(board.columns)
            for j, card in enumerate(column.cards)
            if card.description
        }
        linked = {target for blocks in descriptions.values() for target in page_links(blocks)}
        missing = frozenset(t for t in linked if not self._repository.page_exists(workspace, t))
        return BoardView(page.summary, version, board, descriptions, missing)


class SaveBoard:
    """Enregistre le tableau entier, à condition que la page n'ait pas changé entre-temps ; rend la nouvelle version.
    Les nouveaux commentaires sont signés author et datés par le wiki ; ceux des autres ne changent pas."""

    def __init__(self, repository: WorkspaceRepository, clock: Clock = SYSTEM_CLOCK) -> None:
        self._repository = repository
        self._clock = clock

    def __call__(self, workspace: str, page_id: PageId, board: Board, version: str, author: str = "") -> str:
        _board_page(self._repository, workspace, page_id)
        before, _ = self._repository.read_typed(workspace, page_id, KANBAN_TYPE)
        signed = sign_comments(before, board, author, self._clock.now())
        return self._repository.write_typed(workspace, page_id, KANBAN_TYPE, signed, version)


def _board_page(repository: WorkspaceRepository, workspace: str, page_id: PageId) -> Page:
    page = repository.get_page(workspace, page_id)
    if not is_kanban(page):
        raise NotABoard(f"« {page.title} » n'est pas un tableau Kanban")
    return page

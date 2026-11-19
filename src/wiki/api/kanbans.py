"""Routes des tableaux Kanban (un type de page du wiki) : créer un tableau sous une page, l'ouvrir, l'enregistrer."""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

from wiki.api.errors import parse_page_id
from wiki.api.schemas import BlockOut, ChildPageIn, PageSummaryOut, block_out
from wiki.application.kanbans import BoardView, CreateBoard, OpenBoard, SaveBoard
from wiki.application.ports import WorkspaceRepository
from wiki.domain.kanban import Board, Card, Checklist, ChecklistItem, Column, Comment


class ChecklistItemIO(BaseModel):
    text: str
    done: bool = False


class ChecklistIO(BaseModel):
    name: str
    items: list[ChecklistItemIO] = []


class CommentIO(BaseModel):
    author: str
    date: str
    text: str


class CardIO(BaseModel):
    title: str
    description: str = ""
    checklists: list[ChecklistIO] = []
    comments: list[CommentIO] = []
    color: str = ""
    due: str = ""
    tags: list[str] = []
    description_blocks: list[BlockOut] | None = None  # la description mise en forme, pour l'affichage (lecture seule)

    def card(self) -> Card:
        return Card(
            self.title,
            self.description,
            tuple(Checklist(k.name, tuple(ChecklistItem(i.text, i.done) for i in k.items)) for k in self.checklists),
            tuple(Comment(c.author, c.date, c.text) for c in self.comments),
            self.color,
            self.due,
            tuple(self.tags),
        )


class ColumnIO(BaseModel):
    title: str
    cards: list[CardIO] = []


class BoardOut(BaseModel):
    id: str
    title: str
    version: str
    columns: list[ColumnIO]

    @classmethod
    def of(cls, view: BoardView) -> BoardOut:
        def card(c: Card, at: tuple[int, int]) -> CardIO:
            blocks = view.descriptions.get(at)
            return CardIO(
                title=c.title, description=c.description, color=c.color, due=c.due, tags=list(c.tags),
                checklists=[ChecklistIO(name=k.name, items=[ChecklistItemIO(text=i.text, done=i.done) for i in k.items])
                            for k in c.checklists],
                comments=[CommentIO(author=m.author, date=m.date, text=m.text) for m in c.comments],
                description_blocks=[block_out(b, view.missing_pages) for b in blocks] if blocks else None,
            )

        return cls(
            id=str(view.page.id), title=view.page.title, version=view.version,
            columns=[ColumnIO(title=col.title, cards=[card(c, (i, j)) for j, c in enumerate(col.cards)])
                     for i, col in enumerate(view.board.columns)],
        )


class BoardIn(BaseModel):
    version: str
    columns: list[ColumnIO]

    def board(self) -> Board:
        return Board(tuple(Column(col.title, tuple(c.card() for c in col.cards)) for col in self.columns))


class SavedOut(BaseModel):
    version: str


def kanban_routes(repository: WorkspaceRepository) -> APIRouter:
    router = APIRouter()
    create = CreateBoard(repository)
    open_board = OpenBoard(repository)
    save = SaveBoard(repository)

    @router.post("/api/workspaces/{workspace}/kanbans/{page_id:path}", status_code=201)
    def new_board(workspace: str, page_id: str, body: ChildPageIn) -> PageSummaryOut:
        """Un tableau créé sous la page, à un endroit de celle-ci (son lien y apparaît), avec trois colonnes."""
        return PageSummaryOut.of(create(workspace, parse_page_id(page_id), body.title, body.position, body.version))

    @router.get("/api/workspaces/{workspace}/kanban/{page_id:path}", response_model_exclude_none=True)
    def get_board(workspace: str, page_id: str) -> BoardOut:
        return BoardOut.of(open_board(workspace, parse_page_id(page_id)))

    @router.put("/api/workspaces/{workspace}/kanban/{page_id:path}")
    def put_board(workspace: str, page_id: str, body: BoardIn, request: Request) -> SavedOut:
        """Les nouveaux commentaires sont signés par la personne connectée (ou la clé d'API), datés par le wiki."""
        return SavedOut(version=save(workspace, parse_page_id(page_id), body.board(), body.version, request.state.login))

    return router

"""Routes des tableaux Kanban (un type de page du wiki) : créer un tableau sous une page, l'ouvrir ; ajouter, modifier, placer,
supprimer une carte (une page chacune) ; changer les colonnes."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from wiki.api.errors import parse_page_id
from wiki.api.schemas import BlockOut, ChecklistIO, ChildPageIn, ColumnChangeIn, CommentIO, PageSummaryOut, SavedOut, block_out
from wiki.application.kanbans import (
    AddCard, BoardView, CardEntry, ChangeCard, ChangeColumns, CreateBoard, DeleteCard, OpenBoard, OrderCards,
)
from wiki.application.ports import WorkspaceRepository


class CardIn(BaseModel):
    """Une carte modifiée dans sa fenêtre : la version modifiée et tous ses champs (sa colonne et son rang changent quand on la
    place)."""

    version: str
    title: str
    description: str = ""
    checklists: list[ChecklistIO] = []
    comments: list[CommentIO] = []
    color: str = ""
    due: str = ""
    tags: list[str] = []

    def changes(self) -> dict:
        return {"title": self.title, "description": self.description, "color": self.color, "due": self.due, "tags": self.tags,
                "checklists": [k.to_domain() for k in self.checklists], "comments": [c.to_domain() for c in self.comments]}


class CardOut(BaseModel):
    id: str
    version: str
    title: str
    description: str = ""
    checklists: list[ChecklistIO] = []
    comments: list[CommentIO] = []
    color: str = ""
    due: str = ""
    tags: list[str] = []
    description_blocks: list[BlockOut] | None = None  # la description mise en forme, pour l'affichage (lecture seule)


class ColumnOut(BaseModel):
    title: str
    cards: list[CardOut] = []


class BoardOut(BaseModel):
    id: str
    title: str
    version: str
    columns: list[ColumnOut]

    @classmethod
    def of(cls, view: BoardView) -> BoardOut:
        def card(entry: CardEntry) -> CardOut:
            c, blocks = entry.card, view.descriptions.get(entry.id)
            return CardOut(
                id=str(entry.id), version=entry.version, title=c.title, description=c.description, color=c.color, due=c.due,
                tags=list(c.tags), checklists=[ChecklistIO.of(k) for k in c.checklists], comments=[CommentIO.of(m) for m in c.comments],
                description_blocks=[block_out(b, view.missing_pages) for b in blocks] if blocks else None,
            )

        return cls(id=str(view.page.id), title=view.page.title, version=view.version,
                   columns=[ColumnOut(title=col.title, cards=[card(e) for e in col.cards]) for col in view.board.columns])


class NewCardIn(BaseModel):
    column: str
    title: str


class NewCardOut(BaseModel):
    id: str
    version: str


class OrderIn(BaseModel):
    column: str
    cards: list[str]  # les cartes de la colonne, dans l'ordre voulu


class PlacedOut(BaseModel):
    versions: dict[str, str]  # la nouvelle version de chaque carte réécrite


class ColumnsIn(BaseModel):
    columns: list[ColumnChangeIn]  # les colonnes voulues, dans l'ordre


def kanban_routes(repository: WorkspaceRepository) -> APIRouter:
    router = APIRouter()
    create, open_board, add_card, change_card = CreateBoard(repository), OpenBoard(repository), AddCard(repository), ChangeCard(repository)
    order_cards, delete_card, change_columns = OrderCards(repository), DeleteCard(repository), ChangeColumns(repository)

    @router.post("/api/workspaces/{workspace}/kanbans/{page_id:path}", status_code=201)
    def new_board(workspace: str, page_id: str, body: ChildPageIn) -> PageSummaryOut:
        """Un tableau créé sous la page, à un endroit de celle-ci (son lien y apparaît), avec trois colonnes."""
        return PageSummaryOut.of(create(workspace, parse_page_id(page_id), body.title, body.position, body.version))

    @router.get("/api/workspaces/{workspace}/kanban/{page_id:path}", response_model_exclude_none=True)
    def get_board(workspace: str, page_id: str) -> BoardOut:
        return BoardOut.of(open_board(workspace, parse_page_id(page_id)))

    @router.post("/api/workspaces/{workspace}/kanban-cards/{page_id:path}", status_code=201)
    def new_card(workspace: str, page_id: str, body: NewCardIn) -> NewCardOut:
        """Une carte ajoutée à la fin d'une colonne du tableau : une page sous lui."""
        entry = add_card(workspace, parse_page_id(page_id), body.column, body.title)
        return NewCardOut(id=str(entry.id), version=entry.version)

    @router.put("/api/workspaces/{workspace}/kanban-card/{page_id:path}")
    def put_card(workspace: str, page_id: str, body: CardIn, request: Request) -> SavedOut:
        """Les nouveaux commentaires sont signés par la personne connectée (ou la clé d'API), datés par le wiki."""
        return SavedOut(version=change_card(workspace, parse_page_id(page_id), body.changes(), body.version, request.state.login))

    @router.delete("/api/workspaces/{workspace}/kanban-card/{page_id:path}", status_code=204)
    def remove_card(workspace: str, page_id: str) -> Response:
        """La carte va à la corbeille, d'où elle se restaure comme une page."""
        delete_card(workspace, parse_page_id(page_id))
        return Response(status_code=204)

    @router.put("/api/workspaces/{workspace}/kanban-order/{page_id:path}")
    def order(workspace: str, page_id: str, body: OrderIn) -> PlacedOut:
        """Les cartes d'une colonne, dans l'ordre voulu : celle qu'on vient d'y lâcher y entre."""
        versions = order_cards(workspace, parse_page_id(page_id), body.column, [parse_page_id(i) for i in body.cards])
        return PlacedOut(versions={str(card_id): version for card_id, version in versions.items()})

    @router.put("/api/workspaces/{workspace}/kanban-columns/{page_id:path}", status_code=204)
    def put_columns(workspace: str, page_id: str, body: ColumnsIn) -> Response:
        """Les colonnes voulues, dans l'ordre : une colonne renommée garde ses cartes, une colonne supprimée envoie les siennes à la
        corbeille."""
        change_columns(workspace, parse_page_id(page_id), [c.to_domain() for c in body.columns])
        return Response(status_code=204)

    return router

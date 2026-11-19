"""Le Kanban pour une IA : lire un tableau, carte par carte (avec la page et la version de chacune), et ses opérations sans
réécrire le tableau. Aucune règle ici : elles sont dans les cas d'usage (application/kanbans.py)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from wiki.application.ai_writing import CreatePageAtEnd
from wiki.application.kanbans import AddCard, CardEntry, ChangeCard, MoveCard, OpenBoard
from wiki.application.ports import WorkspaceRepository
from wiki.domain.kanban import KANBAN_TYPE
from wiki.domain.model import TYPE_PROPERTY, PageId, PageSummary

COLOR_FIELD = "rouge, orange, jaune, vert, cyan, violet, ou rien"


class AiChecklist(BaseModel):
    name: str
    done: int = Field(description="Éléments cochés.")
    total: int = Field(description="Éléments.")


class AiCard(BaseModel):
    page: str = Field(description="La page de la carte : pour update_kanban_card et move_kanban_card.")
    version: str
    title: str
    description: str = ""
    color: str = ""
    due: str = Field("", description="Son échéance (AAAA-MM-JJ), vide sans échéance.")
    tags: list[str] = []
    checklists: list[AiChecklist] = []
    comments: int = Field(0, description="Le nombre de ses commentaires (son texte, lu avec read_page, les donne).")


class AiColumn(BaseModel):
    title: str
    cards: list[AiCard] = []


class AiBoard(BaseModel):
    workspace: str
    page: str
    title: str
    columns: list[AiColumn] = Field(description="Les colonnes, dans l'ordre, chacune avec ses cartes dans l'ordre.")


def _card(entry: CardEntry) -> AiCard:
    c = entry.card
    return AiCard(page=str(entry.id), version=entry.version, title=c.title, description=c.description, color=c.color, due=c.due,
                  tags=list(c.tags), checklists=[AiChecklist(name=k.name, done=k.progress[0], total=k.progress[1]) for k in c.checklists],
                  comments=len(c.comments))


class AiKanbanTools:
    """Les opérations du serveur MCP sur les tableaux Kanban."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._create = CreatePageAtEnd(repository)
        self._open = OpenBoard(repository)
        self._add = AddCard(repository)
        self._change = ChangeCard(repository)
        self._move = MoveCard(repository)

    def create(self, workspace: str, parent: PageId, title: str, section: str | None) -> PageSummary:
        return self._create(workspace, parent, title, "", {TYPE_PROPERTY: KANBAN_TYPE}, section).page

    def read(self, workspace: str, board: PageId) -> AiBoard:
        view = self._open(workspace, board)
        return AiBoard(workspace=workspace, page=str(board), title=view.page.title,
                       columns=[AiColumn(title=c.title, cards=[_card(e) for e in c.cards]) for c in view.board.columns])

    def add(self, workspace: str, board: PageId, column: str, title: str, fields: dict) -> PageSummary:
        entry = self._add(workspace, board, column, title, fields)
        return PageSummary(entry.id, entry.card.title)

    def change(self, workspace: str, card: PageId, fields: dict) -> str:
        return self._change(workspace, card, {name: value for name, value in fields.items() if value is not None})

    def move(self, workspace: str, card: PageId, column: str, position: int | None) -> AiBoard:
        """Rend le tableau, la carte à sa nouvelle place (les rangs de ses voisines ont pu changer)."""
        self._move(workspace, card, column, position)
        return self.read(workspace, card.parent)

"""Les commentaires d'un Kanban écrit en Markdown (par l'éditeur de la page ou par une IA) : signés et datés par le
wiki, jamais au nom d'un autre (domain/kanban.py sign_comments)."""

from __future__ import annotations

from datetime import datetime

from wiki.application.ports import WorkspaceRepository
from wiki.domain.kanban import KANBAN_TYPE, Board, is_kanban, sign_comments
from wiki.domain.model import (
    Page,
)


def comment_time() -> str:
    """L'heure d'un commentaire de Kanban, celle du wiki : « AAAA-MM-JJ HH:MM »."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def signed_board(
    repository: WorkspaceRepository, workspace: str, page: Page, markdown: str, author: str
) -> Board | None:
    """Pour un Kanban écrit en Markdown : le tableau à enregistrer, ses nouveaux commentaires signés author et datés
    par le wiki ; ForeignComment si le commentaire de quelqu'un d'autre change. None pour une autre page."""
    if not is_kanban(page):
        return None
    before, _ = repository.read_typed(workspace, page.id, KANBAN_TYPE)
    return sign_comments(before, repository.typed_of(KANBAN_TYPE, markdown), author, comment_time())

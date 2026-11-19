"""Ce que les outils du serveur MCP ont en commun : leurs annotations, le workspace visé, l'auteur, et la traduction
d'une erreur métier en message pour l'IA."""

from __future__ import annotations

from collections.abc import Callable

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from starlette.requests import Request

from wiki.api.errors import error_message
from wiki.api.ai_models import (
    PageRef,
)
from wiki.api.scope import check_workspace, key_workspaces
from wiki.application.ports import WorkspaceNotFound
from wiki.domain.model import InvalidPageId, PageId

READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
OVERWRITE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False)


def allowed_workspaces(ctx: Context) -> tuple[str, ...] | None:
    """Les workspaces de la clé d'API, ou None pour une personne connectée (tous)."""
    return key_workspaces(ctx.request_context.request)  # type: ignore[arg-type]


def author(ctx: Context) -> str:
    """Qui écrit : le nom de la clé d'API (« clé chatgpt »), ou la personne connectée."""
    return ctx.request_context.request.state.login  # type: ignore[union-attr]


def target(ctx: Context, workspace: str) -> str:
    """Le workspace visé, s'il est accessible avec la clé d'API ; les workspaces sont indépendants."""
    request: Request = ctx.request_context.request  # type: ignore[assignment]
    try:
        check_workspace(request, workspace)
    except WorkspaceNotFound as error:
        raise ToolError(error_message(error) or str(error)) from None
    return workspace


def parse(raw: str) -> PageId:
    try:
        return PageId.parse(raw)
    except InvalidPageId:
        raise ToolError(f"introuvable : {raw}") from None


def run[T](action: Callable[[], T]) -> T:
    """Exécute l'action ; une erreur métier devient un message lisible pour l'IA."""
    try:
        return action()
    except ToolError:
        raise
    except Exception as error:
        message = error_message(error)
        if message is None:
            raise
        raise ToolError(message) from None


def fiche(name: str, summary) -> PageRef:
    """Une page, pour la réponse d'un outil."""
    return PageRef(workspace=name, page=str(summary.id), title=summary.title)


def optional(raw: str | None) -> PageId | None:
    return parse(raw) if raw else None

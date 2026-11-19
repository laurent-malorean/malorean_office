"""Une clé d'API ne donne accès qu'à ses workspaces (le premier par défaut) ; une personne connectée les voit tous.

Pour une clé, les autres workspaces n'existent pas : on répond « introuvable », pas « interdit ».
"""

from __future__ import annotations

from fastapi import Request

from wiki.application.ports import WorkspaceNotFound


def key_workspaces(request: Request) -> tuple[str, ...] | None:
    """Les workspaces de la clé d'API utilisée, ou None pour une personne connectée (tous)."""
    return getattr(request.state, "workspaces", None)


def key_workspace(request: Request) -> str | None:
    """Le workspace par défaut de la clé d'API utilisée, ou None pour une personne connectée."""
    allowed = key_workspaces(request)
    return allowed[0] if allowed else None


def check_workspace(request: Request, workspace: str) -> None:
    allowed = key_workspaces(request)
    if allowed is not None and workspace not in allowed:
        raise WorkspaceNotFound(workspace)


def workspace_in_path_allowed(request: Request) -> None:
    """Dépendance commune à toutes les routes : contrôle le workspace donné dans l'adresse."""
    if "workspace" in request.path_params:
        check_workspace(request, request.path_params["workspace"])

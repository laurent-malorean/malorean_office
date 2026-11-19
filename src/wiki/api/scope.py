"""Une clé d'API ne donne accès qu'à son workspace ; une personne connectée les voit tous.

Pour une clé, les autres workspaces n'existent pas : on répond « introuvable », pas « interdit ».
"""

from __future__ import annotations

from fastapi import Request

from wiki.application.ports import WorkspaceNotFound


def key_workspace(request: Request) -> str | None:
    """Le workspace de la clé d'API utilisée, ou None pour une personne connectée."""
    return getattr(request.state, "workspace", None)


def check_workspace(request: Request, workspace: str) -> None:
    allowed = key_workspace(request)
    if allowed is not None and workspace != allowed:
        raise WorkspaceNotFound(workspace)


def workspace_in_path_allowed(request: Request) -> None:
    """Dépendance commune à toutes les routes : contrôle le workspace donné dans l'adresse."""
    if "workspace" in request.path_params:
        check_workspace(request, request.path_params["workspace"])

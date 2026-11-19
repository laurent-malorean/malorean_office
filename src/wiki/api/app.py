"""Assemblage de l'API HTTP : connexion (sessions, clés d'API), limites, en-têtes de sécurité, cycle de vie, serveur
MCP ; les routes sont rangées par sujet (pages, corbeille, historique, pièces jointes, cartes mentales, Kanban, CRM),
chacune n'appelant que des cas d'usage."""

from __future__ import annotations

import re
import time
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles

from wiki.api.attachments import attachment_routes
from wiki.api.crm import crm_routes
from wiki.api.errors import install_error_handlers
from wiki.api.events import ChangeHub
from wiki.api.history import history_routes
from wiki.api.kanbans import kanban_routes
from wiki.api.lifecycle import Lifecycle
from wiki.api.limits import BodySizeLimit
from wiki.api.login import PUBLIC_ROUTES, Login, install_login, login_routes
from wiki.api.mcp import create_mcp
from wiki.api.mindmaps import mindmap_routes
from wiki.api.pages import page_routes
from wiki.api.scope import workspace_in_path_allowed
from wiki.api.security import Clock, InMemoryRevokedSessions
from wiki.api.security_headers import install_security_headers
from wiki.api.crm_day import day_routes
from wiki.api.crm_history import action_history_routes
from wiki.api.trash import trash_routes
from wiki.application.clock import SYSTEM_CLOCK
from wiki.application.history import RecordedWrites
from wiki.application.imports import ImportPage, ImportPageAtEnd, ImportPdf, ImportPdfAtEnd
from wiki.application.ports import Accounts, ApiKeys, History, PageChanges, RevokedSessions, WorkspaceRepository
from wiki.application.ports import Clock as DayClock

DEFAULT_MAX_ATTACHMENT_BYTES = 200 * 1024 * 1024
# Taille maximale d'une requête : la connexion, ouverte à tous, n'a besoin que d'un login et d'un mot de passe.
MAX_LOGIN_BYTES = 16 * 1024
MAX_REQUEST_BYTES = 10 * 1024 * 1024
ATTACHMENT_ROUTE = re.compile(r"^/api/workspaces/[^/]+/attachments/")


class FreshStaticFiles(StaticFiles):
    """Le front, que le navigateur revérifie à chaque chargement (réponse « inchangé » s'il est à jour) :
    après une mise à jour du wiki, la nouvelle interface est prise sans vider le cache."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


def _body_limit(path: str) -> int | None:
    if path in PUBLIC_ROUTES:
        return MAX_LOGIN_BYTES
    if ATTACHMENT_ROUTE.match(path):
        return None  # limite propre aux pièces jointes, vérifiée par la route
    return MAX_REQUEST_BYTES


def _mcp(repository: WorkspaceRepository, pdf_import: ImportPdf | None, page_import: ImportPage | None, day_clock: DayClock):
    """Le serveur MCP : ses imports se rangent à la fin de la page parente, comme ceux d'une IA."""
    return create_mcp(
        repository,
        ImportPdfAtEnd(pdf_import, repository) if pdf_import else None,
        ImportPageAtEnd(page_import, repository) if page_import else None,
        day_clock,
    )


def create_app(  # noqa: PLR0913 — l'assemblage : un réglage par paramètre, tous facultatifs sauf deux
    repository: WorkspaceRepository,
    web_dir: Path | None = None,
    *,
    accounts: Accounts,
    secret_key: str,
    api_keys: ApiKeys | None = None,
    secure_cookies: bool = False,
    revoked_sessions: RevokedSessions | None = None,
    max_attachment_bytes: int = DEFAULT_MAX_ATTACHMENT_BYTES,
    pdf_import: ImportPdf | None = None,
    page_import: ImportPage | None = None,
    page_changes: PageChanges | None = None,
    history: History | None = None,
    history_calm: float = 3.0,
    clock: Clock = time.time,
    day_clock: DayClock = SYSTEM_CLOCK,  # le jour : les retards des actions (« Ma journée », MCP)
) -> FastAPI:
    hub = ChangeHub()
    login = Login(accounts, secret_key, api_keys, revoked_sessions or InMemoryRevokedSessions(), clock, secure_cookies)
    lifecycle = Lifecycle(hub, page_changes, history, history_calm)
    repository = RecordedWrites(repository, lifecycle.report_write)
    mcp_routes, mcp_sessions = _mcp(repository, pdf_import, page_import, day_clock)
    app = FastAPI(
        title="Wiki", dependencies=[Depends(workspace_in_path_allowed)], lifespan=lifecycle.lifespan(repository, mcp_sessions)
    )
    app.add_middleware(BodySizeLimit, limit_for=_body_limit)
    install_login(app, login)
    install_security_headers(app, login.over_https)
    app.include_router(login_routes(login))
    install_error_handlers(app)
    app.include_router(mindmap_routes(repository))
    app.include_router(kanban_routes(repository))
    app.include_router(crm_routes(repository))
    app.include_router(page_routes(repository, hub, pdf_import, page_import))
    app.include_router(history_routes(repository, history))
    app.include_router(trash_routes(repository))
    app.include_router(day_routes(repository, day_clock))
    app.include_router(action_history_routes(repository, history))
    app.include_router(attachment_routes(repository, max_attachment_bytes))
    app.router.routes.extend(mcp_routes)  # le serveur MCP (plugin ChatGPT, Claude…), sous la même protection
    if web_dir is not None:
        app.mount("/", FreshStaticFiles(directory=web_dir, html=True), name="web")
    return app

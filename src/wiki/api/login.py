"""La connexion : toute l'API est réservée aux comptes connectés et aux clés d'API. Qui fait la requête (une session,
ou la clé d'une IA), les routes de connexion, et le contrôle de chaque requête."""

from __future__ import annotations

import logging
import threading
from urllib.parse import urlsplit

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from wiki.api.mcp import MCP_PATH
from wiki.api.schemas import LoginIn, SessionOut
from wiki.api.security import Clock, LoginThrottle, SessionSigner
from wiki.application.history import current_author
from wiki.application.ports import Accounts, ApiKey, ApiKeys, RevokedSessions

log = logging.getLogger("wiki")

SESSION_COOKIE = "wiki_session"
SESSION_DURATION = 12 * 3600
MAX_SIMULTANEOUS_CHECKS = 2
WRITING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Seules routes de l'API accessibles sans être connecté.
PUBLIC_ROUTES = {"/api/connexion", "/api/deconnexion"}


def cross_site(request: Request) -> bool:
    """La requête vient-elle d'un autre site ? D'après Sec-Fetch-Site (donné par le navigateur), sinon d'après Origin ;
    sans l'un ni l'autre (une IA, un outil), non."""
    site = request.headers.get("sec-fetch-site")
    if site:
        return site not in ("same-origin", "none")
    origin = request.headers.get("origin")
    return bool(origin) and urlsplit(origin).netloc != request.headers.get("host", "")


class Login:
    """Qui fait la requête : le compte d'une session valide, ou la clé d'API d'une IA."""

    def __init__(
        self, accounts: Accounts, secret_key: str, api_keys: ApiKeys | None, revoked: RevokedSessions, clock: Clock,
        secure_cookies: bool,
    ) -> None:
        self.accounts = accounts
        self.revoked = revoked
        self.sessions = SessionSigner(secret_key, SESSION_DURATION, clock)
        self.throttle = LoginThrottle(clock)
        self.checking = threading.BoundedSemaphore(MAX_SIMULTANEOUS_CHECKS)
        self._api_keys = api_keys
        self._secure_cookies = secure_cookies

    def over_https(self, request: Request) -> bool:
        """Reçue en HTTPS (directement, ou par le relais local qui le dit : X-Forwarded-Proto), ou le réglage
        WIKI_SECURE_COOKIES : le cookie est réservé au HTTPS et le navigateur y reste, sans dépendre d'un oubli."""
        return self._secure_cookies or request.url.scheme == "https"

    def session_login(self, request: Request) -> str | None:
        """Le login d'une session valide : bien signée, pas expirée, pas fermée, et dont le compte
        existe toujours avec le même mot de passe."""
        session = self.sessions.read(request.cookies.get(SESSION_COOKIE))
        if session is None or self.revoked.is_revoked(session.id):
            return None
        return session.login if self.accounts.session_stamp(session.login) == session.stamp else None

    def api_key(self, request: Request) -> ApiKey | None:
        """Une IA s'identifie par « Authorization: Bearer <clé d'API> », ou, pour le serveur MCP,
        par la clé dans l'adresse (/api/mcp/<clé>) quand elle ne sait pas envoyer d'en-tête."""
        scheme, _, key = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer":
            key = ""
        if not key and request.url.path.startswith(f"{MCP_PATH}/"):
            key = request.url.path.removeprefix(f"{MCP_PATH}/")
        if self._api_keys is None or not key.strip():
            return None
        return self._api_keys.identify(key.strip())


def install_login(app: FastAPI, login: Login) -> None:
    """Chaque requête de l'API passe par ici : refusée si elle ne vient pas d'un compte connecté ni d'une clé d'API."""

    @app.middleware("http")
    async def require_login(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.method in WRITING_METHODS and cross_site(request):
            # Une écriture venue d'un autre site, avec le cookie de la personne : refusée. Une IA, elle, s'identifie
            # par sa clé, qu'une page d'un autre site ne peut pas joindre à son insu.
            if request.cookies.get(SESSION_COOKIE) is not None or login.api_key(request) is None:
                return JSONResponse(status_code=403, content={"detail": "Requête venue d'un autre site : refusée."})
        if request.url.path.startswith("/api/") and request.url.path not in PUBLIC_ROUTES:
            name = login.session_login(request)
            workspaces = None
            if name is None and (key := login.api_key(request)) is not None:
                name, workspaces = f"clé {key.name}", key.workspaces
            if name is None:
                return JSONResponse(status_code=401, content={"detail": "Connexion requise."})
            request.state.login = name
            request.state.workspaces = workspaces  # None : tous les workspaces
            current_author.set(name)  # l'auteur des écritures de cette requête
        return await call_next(request)


def login_routes(login: Login) -> APIRouter:
    """Se connecter, se déconnecter, savoir qui l'on est."""
    router = APIRouter()

    @router.post("/api/connexion")
    def log_in(body: LoginIn, request: Request, response: Response) -> SessionOut:
        address = request.client.host if request.client else "inconnue"
        if not login.throttle.attempt(address, body.login):
            log.warning("connexion bloquée (trop d'essais) : login %r depuis %s", body.login, address)
            raise HTTPException(status_code=429, detail="Trop d'essais : réessayez dans quelques minutes.")
        with login.checking:  # une vérification coûte ~16 Mo : peu à la fois, même sous une avalanche d'essais
            valid = login.accounts.check(body.login, body.password)
        if not valid:
            log.warning("connexion refusée : login %r depuis %s", body.login, address)
            raise HTTPException(status_code=401, detail="Identifiant ou mot de passe incorrect.")
        login.throttle.success(address, body.login)
        response.set_cookie(
            SESSION_COOKIE,
            login.sessions.issue(body.login, login.accounts.session_stamp(body.login)),
            max_age=SESSION_DURATION,
            httponly=True,
            samesite="lax",
            secure=login.over_https(request),
        )
        return SessionOut(login=body.login)

    @router.post("/api/deconnexion", status_code=204)
    def log_out(request: Request, response: Response) -> None:
        # La session est fermée côté serveur : une copie du cookie ne vaut plus rien.
        session = login.sessions.read(request.cookies.get(SESSION_COOKIE))
        if session is not None:
            login.revoked.revoke(session.id, session.expires)
        response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax", secure=login.over_https(request))

    @router.get("/api/session")
    def session(request: Request) -> SessionOut:
        return SessionOut(login=request.state.login)

    return router

"""Affichage d'une page dans un navigateur sans écran (Playwright, Chromium), pour les pages construites en
JavaScript. Fonctionnalité facultative (import_navigateur dans fonctionnalites.toml) : gourmande, mesurée à
~450 à 650 Mo de mémoire le temps de l'affichage (~1 s), rendus ensuite.

Comme pour le téléchargement simple, rien ne doit atteindre le réseau local : chaque requête de la page
(document, scripts, images, appels du JavaScript, redirections) est vérifiée avant de partir ; les WebSockets
et les service workers sont bloqués. Un seul affichage à la fois.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

from wiki.application.ports import FetchError, ForbiddenAddress, InvalidAddress
from wiki.infrastructure.web_fetch import MAX_REDIRECTS, USER_AGENT, _resolve, is_public

QUIET_WAIT_MS = 5000  # après le chargement, attente que la page cesse ses requêtes (au plus)


class BrowserRenderer:
    def __init__(
        self,
        *,
        timeout: float = 30,
        allow: Callable[[str], bool] = is_public,
        resolve: Callable[[str, int], list[str]] = _resolve,
    ) -> None:
        self._timeout_ms = timeout * 1000
        self._allow = allow
        self._resolve = resolve
        # Playwright (synchrone) ne tourne pas dans une boucle asyncio : un fil à lui, et un affichage à la fois.
        self._thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="navigateur")

    def render(self, url: str) -> bytes:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise InvalidAddress("adresse invalide : seules les adresses http et https sont acceptées")
        if not self._allowed(url):
            raise ForbiddenAddress("adresse du réseau local refusée")
        return self._thread.submit(self._render, url).result()

    def _allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return False
        try:
            addresses = self._resolve(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
        except (OSError, ValueError):
            return False
        return bool(addresses) and all(self._allow(a) for a in addresses)

    def _render(self, url: str) -> bytes:
        from playwright.sync_api import Error, TimeoutError, sync_playwright  # chargé seulement si on s'en sert

        def check(route) -> None:
            # Le navigateur suivrait seul une redirection, sans repasser ici : on les suit soi-même, en vérifiant
            # chaque étape, et la page ne reçoit que la réponse finale.
            target = route.request.url
            try:
                for _ in range(MAX_REDIRECTS + 1):
                    if not self._allowed(target):
                        route.abort("blockedbyclient")
                        return
                    response = route.fetch(url=target, max_redirects=0, timeout=self._timeout_ms)
                    location = response.headers.get("location")
                    if not (300 <= response.status < 400 and location):
                        route.fulfill(response=response)
                        return
                    target = urljoin(target, location)
                route.abort("failed")  # trop de redirections
            except Error:
                route.abort("failed")

        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    context = browser.new_context(user_agent=USER_AGENT, service_workers="block")
                    context.route("**/*", check)
                    context.route_web_socket("**/*", lambda socket: socket.close())
                    page = context.new_page()
                    page.goto(url, wait_until="load", timeout=self._timeout_ms)
                    try:
                        page.wait_for_load_state("networkidle", timeout=QUIET_WAIT_MS)
                    except TimeoutError:
                        pass  # page qui ne cesse jamais ses requêtes : on prend ce qui est affiché
                    return page.content().encode()
                finally:
                    browser.close()
        except Error as error:
            raise FetchError(f"affichage impossible : {error.message.splitlines()[0]}") from None

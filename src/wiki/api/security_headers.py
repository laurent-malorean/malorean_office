"""Les en-têtes de sécurité de toutes les réponses : le wiki ne s'affiche pas dans le cadre d'un autre site, et ses
pages ne chargent que ce qui vient de lui. Une réponse qui a déjà les siens (pièce jointe : sandbox) les garde."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI, Request

# Les pages du wiki ne chargent que ce qui vient de lui ; les styles posés sur les éléments (barre d'avancement,
# retrait de l'arborescence) et les images data: (export de la carte mentale en PNG) sont permis.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


def install_security_headers(app: FastAPI, over_https: Callable[[Request], bool]) -> None:
    """Ajoute les en-têtes à chaque réponse, et HSTS quand la requête est reçue en HTTPS."""

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if over_https(request):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response

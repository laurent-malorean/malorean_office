"""L'adresse d'une page web qu'on accepte de lire (import d'une page, affichage dans le navigateur) : http ou https."""

from __future__ import annotations

from urllib.parse import SplitResult, urlsplit

from wiki.application.ports import InvalidAddress


def http_address(url: str) -> SplitResult:
    """L'adresse découpée ; InvalidAddress si ce n'est pas du http ou https avec un nom de machine."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InvalidAddress("adresse invalide : seules les adresses http et https sont acceptées")
    return parts

"""Sessions et protection de la connexion.

Une session est un cookie signé (HMAC-SHA256) : « login|expiration|identifiant|marque du compte » + signature.
Changer la clé secrète déconnecte tout le monde. La marque du compte change avec son mot de passe et
disparaît avec lui ; l'identifiant permet de fermer la session à la déconnexion.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass

Clock = Callable[[], float]


@dataclass(frozen=True)
class Session:
    login: str
    expires: int
    id: str
    stamp: str


class SessionSigner:
    def __init__(self, secret_key: str, duration: int, clock: Clock) -> None:
        self._key = hashlib.sha256(secret_key.encode()).digest()
        self._duration = duration
        self._clock = clock

    def issue(self, login: str, stamp: str | None) -> str:
        session_id = secrets.token_urlsafe(16)
        payload = f"{login}|{int(self._clock()) + self._duration}|{session_id}|{stamp or ''}".encode()
        return f"{_b64(payload)}.{_b64(self._sign(payload))}"

    def read(self, token: str | None) -> Session | None:
        """La session, ou None si le cookie est absent, falsifié ou expiré."""
        try:
            encoded, signature = (token or "").split(".")
            payload = _unb64(encoded)
            if not hmac.compare_digest(_unb64(signature), self._sign(payload)):
                return None
            login, expires, session_id, stamp = payload.decode().split("|")
            session = Session(login, int(expires), session_id, stamp)
        except (ValueError, UnicodeDecodeError):
            return None
        return session if self._clock() < session.expires else None

    def _sign(self, payload: bytes) -> bytes:
        return hmac.new(self._key, payload, hashlib.sha256).digest()


class InMemoryRevokedSessions:
    """Sessions fermées, gardées en mémoire (perdues au redémarrage) : pour les tests."""

    def __init__(self) -> None:
        self._revoked: set[str] = set()

    def revoke(self, session_id: str, expires: int) -> None:
        self._revoked.add(session_id)

    def is_revoked(self, session_id: str) -> bool:
        return session_id in self._revoked


class LoginThrottle:
    """Après trop d'échecs depuis une même adresse, les essais sont refusés un moment."""

    def __init__(self, clock: Clock, max_failures: int = 5, window: int = 5 * 60) -> None:
        self._clock = clock
        self._max = max_failures
        self._window = window
        self._failures: dict[str, list[float]] = {}

    def blocked(self, key: str) -> bool:
        now = self._clock()
        recent = [t for t in self._failures.get(key, []) if now - t < self._window]
        self._failures[key] = recent
        return len(recent) >= self._max

    def failure(self, key: str) -> None:
        self._failures.setdefault(key, []).append(self._clock())

    def success(self, key: str) -> None:
        self._failures.pop(key, None)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))

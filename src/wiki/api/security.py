"""Sessions et protection de la connexion.

Une session est un cookie signé (HMAC-SHA256) : « login|expiration » + signature.
Le serveur ne stocke rien d'autre que sa clé secrète ; changer la clé déconnecte tout le monde.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from collections.abc import Callable

Clock = Callable[[], float]


class SessionSigner:
    def __init__(self, secret_key: str, duration: int, clock: Clock) -> None:
        self._key = hashlib.sha256(secret_key.encode()).digest()
        self._duration = duration
        self._clock = clock

    def issue(self, login: str) -> str:
        payload = f"{login}|{int(self._clock()) + self._duration}".encode()
        return f"{_b64(payload)}.{_b64(self._sign(payload))}"

    def read(self, token: str | None) -> str | None:
        """Le login de la session, ou None si le cookie est absent, falsifié ou expiré."""
        try:
            encoded, signature = (token or "").split(".")
            payload = _unb64(encoded)
            if not hmac.compare_digest(_unb64(signature), self._sign(payload)):
                return None
            login, expires = payload.decode().rsplit("|", 1)
        except (ValueError, UnicodeDecodeError):
            return None
        return login if self._clock() < int(expires) else None

    def _sign(self, payload: bytes) -> bytes:
        return hmac.new(self._key, payload, hashlib.sha256).digest()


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

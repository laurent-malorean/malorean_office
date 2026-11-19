"""Sessions et protection de la connexion.

Une session est un cookie signé (HMAC-SHA256) : « login|expiration|identifiant|marque du compte » + signature.
Changer la clé secrète déconnecte tout le monde. La marque du compte change avec son mot de passe et
disparaît avec lui ; l'identifiant permet de fermer la session à la déconnexion.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import secrets
import threading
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
    """Après trop d'échecs depuis une même adresse, ou sur un même compte, les essais sont refusés un moment.

    Un essai compte dès qu'il est accepté, avant la vérification du mot de passe : des essais envoyés en
    même temps ne passent pas la limite. Une connexion réussie efface les essais de l'adresse et du compte.
    Les adresses IPv6 comptent par bloc /64, celui qu'un abonnement internet reçoit d'un coup.
    """

    def __init__(self, clock: Clock, per_address: int = 5, per_account: int = 10, window: int = 5 * 60) -> None:
        self._clock = clock
        self._per_address = per_address
        self._per_account = per_account
        self._window = window
        self._lock = threading.Lock()
        self._attempts: list[tuple[float, str, str]] = []  # (heure, adresse, login)

    def attempt(self, address: str, login: str) -> bool:
        """Compte l'essai et dit s'il peut avoir lieu ; False : trop d'essais, rien n'est compté."""
        network = _network(address)
        with self._lock:
            now = self._clock()
            self._attempts = [a for a in self._attempts if now - a[0] < self._window]
            if sum(a[1] == network for a in self._attempts) >= self._per_address:
                return False
            if sum(a[2] == login for a in self._attempts) >= self._per_account:
                return False
            self._attempts.append((now, network, login))
            return True

    def success(self, address: str, login: str) -> None:
        network = _network(address)
        with self._lock:
            self._attempts = [a for a in self._attempts if a[1] != network and a[2] != login]

    def tracked(self) -> int:
        return len(self._attempts)


def _network(address: str) -> str:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return str(ip.ipv4_mapped)
        return str(ipaddress.IPv6Network(f"{ip}/64", strict=False))
    return str(ip)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))

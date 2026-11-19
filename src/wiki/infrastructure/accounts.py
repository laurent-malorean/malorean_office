"""Comptes stockés dans un fichier texte : une ligne « login:empreinte » par compte.

L'empreinte est calculée avec scrypt (bibliothèque standard), salée : le mot de passe
n'est jamais écrit, et deux comptes au même mot de passe ont des empreintes différentes.
Le fichier est destiné à `_SECRET/`, exclu de git.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import threading
from pathlib import Path

from wiki.infrastructure.watched_file import WatchedFile

# Paramètres scrypt : coût mémoire ~16 Mo par vérification, raisonnable pour un serveur.
_N, _R, _P = 2**14, 8, 1
_LOGIN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return "$".join(["scrypt", str(_N), str(_R), str(_P), _b64(salt), _b64(digest)])


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Empreinte de référence : vérifier un login inconnu prend autant de temps qu'un login connu.
_DUMMY = hash_password(secrets.token_hex(8))


def _parse(text: str) -> dict[str, str]:
    accounts = {}
    for line in text.splitlines():
        login, sep, stored = line.strip().partition(":")
        if sep and not login.startswith("#") and _LOGIN.match(login):
            accounts[login] = stored
    return accounts


class FileAccounts:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._file = WatchedFile(path, _parse, dict)

    def check(self, login: str, password: str) -> bool:
        stored = self._file.read().get(login)
        valid = verify_password(password, stored or _DUMMY)
        return valid and stored is not None

    def session_stamp(self, login: str) -> str | None:
        """Dérivée de l'empreinte du mot de passe (sel compris) : change à chaque changement de mot de passe."""
        stored = self._file.read().get(login)
        return None if stored is None else hashlib.sha256(stored.encode()).hexdigest()[:16]

    def logins(self) -> list[str]:
        return sorted(self._file.read())

    def save(self, login: str, password: str) -> None:
        """Ajoute le compte, ou change son mot de passe s'il existe."""
        if not _LOGIN.match(login):
            raise ValueError("login invalide : lettres, chiffres, point, tiret ou souligné, sans espace")
        if not password:
            raise ValueError("le mot de passe ne peut pas être vide")
        with self._lock:
            accounts = self._read()
            accounts[login] = hash_password(password)
            self._write(accounts)

    def remove(self, login: str) -> bool:
        with self._lock:
            accounts = self._read()
            if accounts.pop(login, None) is None:
                return False
            self._write(accounts)
            return True

    def _read(self) -> dict[str, str]:
        """Copie modifiable, pour écrire ; les lectures seules lisent self._file.read() directement."""
        return dict(self._file.read())

    def _write(self, accounts: dict[str, str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        text = "# Comptes du wiki : login:empreinte du mot de passe (scrypt). Géré par « uv run wiki-compte ».\n"
        text += "".join(f"{login}:{stored}\n" for login, stored in sorted(accounts.items()))
        temporary = self._path.with_name(f".{self._path.name}.tmp")
        temporary.write_text(text, encoding="utf-8")
        os.chmod(temporary, 0o600)  # lisible par son seul propriétaire
        os.replace(temporary, self._path)

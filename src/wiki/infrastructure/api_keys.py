"""Clés d'API, pour les IA (par exemple un GPT de ChatGPT) : une ligne « nom:empreinte » par clé.

Une clé est longue et tirée au hasard : une empreinte SHA-256 suffit à la protéger (contrairement
à un mot de passe, elle ne peut pas être devinée), et se vérifie assez vite pour chaque requête.
La clé elle-même n'est affichée qu'une fois, à sa création. Fichier destiné à `_SECRET/`.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import threading
from pathlib import Path

_NAME = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_PREFIX = "wiki_"


def _fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class FileApiKeys:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()

    def create(self, name: str) -> str:
        """Crée la clé de ce nom (et remplace l'ancienne s'il y en avait une) ; la rend en clair, une seule fois."""
        if not _NAME.match(name):
            raise ValueError("nom invalide : lettres, chiffres, point, tiret ou souligné, sans espace")
        key = _PREFIX + secrets.token_urlsafe(32)
        with self._lock:
            keys = self._read()
            keys[name] = _fingerprint(key)
            self._write(keys)
        return key

    def identify(self, key: str) -> str | None:
        """Le nom de la clé, ou None si elle n'est pas reconnue."""
        if not key.startswith(_PREFIX):
            return None
        fingerprint = _fingerprint(key)
        found = None
        for name, stored in self._read().items():
            if hmac.compare_digest(stored, fingerprint):
                found = name
        return found

    def names(self) -> list[str]:
        return sorted(self._read())

    def remove(self, name: str) -> bool:
        with self._lock:
            keys = self._read()
            if keys.pop(name, None) is None:
                return False
            self._write(keys)
            return True

    def _read(self) -> dict[str, str]:
        if not self._path.is_file():
            return {}
        keys = {}
        for line in self._path.read_text(encoding="utf-8").splitlines():
            name, sep, stored = line.strip().partition(":")
            if sep and not name.startswith("#") and _NAME.match(name):
                keys[name] = stored
        return keys

    def _write(self, keys: dict[str, str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        text = "# Clés d'API du wiki : nom:empreinte SHA-256. Géré par « uv run wiki-cle ».\n"
        text += "".join(f"{name}:{stored}\n" for name, stored in sorted(keys.items()))
        temporary = self._path.with_name(f".{self._path.name}.tmp")
        temporary.write_text(text, encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, self._path)

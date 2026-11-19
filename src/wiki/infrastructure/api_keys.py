"""Clés d'API, pour les IA (par exemple un GPT de ChatGPT) : une ligne « nom:workspace:empreinte » par clé.

Une clé ne donne accès qu'à son workspace. Elle est longue et tirée au hasard : une empreinte SHA-256
suffit à la protéger (contrairement à un mot de passe, elle ne peut pas être devinée), et se vérifie
assez vite pour chaque requête. La clé elle-même n'est affichée qu'une fois, à sa création.
Fichier destiné à `_SECRET/`.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import threading
from pathlib import Path

from wiki.application.ports import ApiKey
from wiki.infrastructure.watched_file import WatchedFile

_NAME = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_WORKSPACE = re.compile(r"^(?!\.)[A-Za-z0-9._-]{1,64}$")
_PREFIX = "wiki_"


def _fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _parse(text: str) -> dict[str, tuple[str, str]]:
    """Nom → (workspace, empreinte). Une ligne sans workspace (ancien format) est ignorée."""
    keys = {}
    for line in text.splitlines():
        parts = line.strip().split(":")
        if len(parts) == 3 and _NAME.match(parts[0]) and _WORKSPACE.match(parts[1]):
            keys[parts[0]] = (parts[1], parts[2])
    return keys


class FileApiKeys:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._file = WatchedFile(path, _parse, dict)

    def create(self, name: str, workspace: str) -> str:
        """Crée la clé de ce nom pour ce workspace (et remplace l'ancienne s'il y en avait une) ;
        la rend en clair, une seule fois."""
        if not _NAME.match(name):
            raise ValueError("nom invalide : lettres, chiffres, point, tiret ou souligné, sans espace")
        if not _WORKSPACE.match(workspace):
            raise ValueError(f"workspace invalide : {workspace!r}")
        key = _PREFIX + secrets.token_urlsafe(32)
        with self._lock:
            keys = self._read()
            keys[name] = (workspace, _fingerprint(key))
            self._write(keys)
        return key

    def identify(self, key: str) -> ApiKey | None:
        """La clé reconnue (nom et workspace), ou None."""
        if not key.startswith(_PREFIX):
            return None
        fingerprint = _fingerprint(key)
        found = None
        for name, (workspace, stored) in self._file.read().items():
            if hmac.compare_digest(stored, fingerprint):
                found = ApiKey(name, workspace)
        return found

    def all(self) -> list[ApiKey]:
        return [ApiKey(name, workspace) for name, (workspace, _) in sorted(self._file.read().items())]

    def remove(self, name: str) -> bool:
        with self._lock:
            keys = self._read()
            if keys.pop(name, None) is None:
                return False
            self._write(keys)
            return True

    def _read(self) -> dict[str, tuple[str, str]]:
        """Copie modifiable, pour écrire ; les lectures seules lisent self._file.read() directement."""
        return dict(self._file.read())

    def _write(self, keys: dict[str, tuple[str, str]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        text = "# Clés d'API du wiki : nom:workspace:empreinte SHA-256. Géré par « uv run wiki-cle ».\n"
        text += "".join(f"{name}:{workspace}:{stored}\n" for name, (workspace, stored) in sorted(keys.items()))
        temporary = self._path.with_name(f".{self._path.name}.tmp")
        temporary.write_text(text, encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, self._path)

"""Sessions fermées avant leur expiration (déconnexion) : une ligne « identifiant:expiration » par session.

Gardées jusqu'à leur expiration, puis oubliées : passé ce moment, le cookie ne vaut plus rien de toute façon.
Le fichier survit aux redémarrages du wiki. Fichier destiné à `_SECRET/`.
"""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from pathlib import Path


class FileRevokedSessions:
    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self._path = path
        self._clock = clock
        self._lock = threading.Lock()

    def revoke(self, session_id: str, expires: int) -> None:
        with self._lock:
            sessions = self._read()
            sessions[session_id] = expires
            self._write(sessions)

    def is_revoked(self, session_id: str) -> bool:
        return session_id in self._read()

    def _read(self) -> dict[str, int]:
        """Les révocations encore utiles (pas encore expirées)."""
        if not self._path.is_file():
            return {}
        now = self._clock()
        sessions = {}
        for line in self._path.read_text(encoding="utf-8").splitlines():
            session_id, sep, expires = line.strip().partition(":")
            if sep and expires.isdigit() and int(expires) > now:
                sessions[session_id] = int(expires)
        return sessions

    def _write(self, sessions: dict[str, int]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(f"{session_id}:{expires}\n" for session_id, expires in sessions.items())
        temporary = self._path.with_name(f".{self._path.name}.tmp")
        temporary.write_text(text, encoding="utf-8")
        os.chmod(temporary, 0o600)
        os.replace(temporary, self._path)

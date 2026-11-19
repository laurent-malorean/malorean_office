"""Historique des pages d'un workspace, dans un dépôt git qui lui est propre (son dossier .git, caché).

Les pages restent des fichiers ordinaires : git n'ajoute que ce dossier. Une version par enregistrement,
avec son auteur (« laurent », « clé chatgpt », « hors du wiki ») ; les fichiers temporaires du wiki et
les réglages d'Obsidian ne sont pas historisés (règles dans .git/info/exclude, pour ne rien ajouter
au dossier du workspace).
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
from datetime import datetime
from pathlib import Path

from wiki.application.ports import Version, VersionNotFound
from wiki.domain.model import PageId

_EXTENSION = ".md"
_EXCLUDED = ".*.tmp\n.*.envoi\n.obsidian/\n"
_SEPARATOR = "\x1f"
_VERSION_ID = re.compile(r"[0-9a-f]{40}")


class GitHistory:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._lock = threading.Lock()  # une seule écriture git à la fois

    def record(self, workspace: str, author: str, message: str) -> str | None:
        """Enregistre l'état du workspace comme une version ; None s'il n'a pas changé."""
        with self._lock:
            if not self._ensure_repository(workspace):
                return None
            self._git(workspace, "add", "-A")
            if not self._git(workspace, "status", "--porcelain").strip():
                return None
            self._git(workspace, "commit", "-q", "--no-verify", f"--author={author} <wiki@local>", "-m", message)
            return self._git(workspace, "rev-parse", "HEAD").strip()

    def versions(self, workspace: str, page_id: PageId, limit: int = 100) -> list[Version]:
        """Les versions d'une page, la plus récente d'abord, en la suivant si elle a été déplacée (corbeille)."""
        if not (self._dir(workspace) / ".git").is_dir():
            return []
        log = self._git(
            workspace, "log", "--follow", f"-n{limit}", f"--format={_SEPARATOR.join(['%H', '%aI', '%an', '%s'])}",
            "--", _page_path(page_id),
        )
        versions = []
        for line in log.splitlines():
            commit, date, author, message = line.split(_SEPARATOR, 3)
            versions.append(Version(commit, datetime.fromisoformat(date), author, message))
        return versions

    def page_at(self, workspace: str, page_id: PageId, version_id: str) -> str:
        """Le fichier de la page tel qu'il était dans cette version (là où il était alors) ; VersionNotFound si
        ce n'est pas une version de cette page (seuls de vrais identifiants sont acceptés : rien qui ressemble
        à une option de git)."""
        if not _VERSION_ID.fullmatch(version_id) or not (self._dir(workspace) / ".git").is_dir():
            raise VersionNotFound(version_id)
        # Chaque version, suivie du chemin qu'avait alors le fichier (il a pu passer par la corbeille).
        log = self._git(workspace, "log", "--follow", "--name-only", "--format=%H", "--", _page_path(page_id))
        commit = None
        for line in filter(None, log.splitlines()):
            if _VERSION_ID.fullmatch(line):
                commit = line
            elif commit == version_id:
                return self._git(workspace, "show", f"{version_id}:{line}")
        raise VersionNotFound(version_id)

    def tracked(self, workspace: str) -> list[str]:
        return sorted(self._git(workspace, "ls-files").splitlines())

    def _ensure_repository(self, workspace: str) -> bool:
        """Crée le dépôt du workspace s'il manque ; False si le workspace est déjà dans un autre dépôt git
        (le dépôt du code, avec ses workspaces d'exemple) : pas de dépôt imbriqué, pas d'historique."""
        directory = self._dir(workspace)
        if (directory / ".git").is_dir():
            return True
        inside = subprocess.run(
            ["git", "-C", str(directory), "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True
        )
        if inside.returncode == 0:
            return False
        self._git(workspace, "init", "-q")
        (directory / ".git/info").mkdir(parents=True, exist_ok=True)
        (directory / ".git/info/exclude").write_text(_EXCLUDED, encoding="utf-8")
        return True

    def _dir(self, workspace: str) -> Path:
        return self._root / workspace

    def _git(self, workspace: str, *args: str) -> str:
        environment = {**os.environ, "GIT_COMMITTER_NAME": "Wiki", "GIT_COMMITTER_EMAIL": "wiki@local"}
        result = subprocess.run(
            ["git", "-C", str(self._dir(workspace)), "-c", "core.quotepath=false", *args],
            capture_output=True, text=True, check=True, env=environment,
        )
        return result.stdout


def _page_path(page_id: PageId) -> str:
    return "/".join(page_id.segments) + _EXTENSION

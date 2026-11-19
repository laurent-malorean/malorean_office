"""Historique du wiki d'un workspace, dans un dépôt git qui lui est propre : son dossier .git, caché, dans le dossier
wiki/ du workspace (chaque outil d'un workspace a son propre historique).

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
from collections.abc import Sequence
from pathlib import Path

from wiki.application.ports import Version, VersionNotFound
from wiki.domain.model import PageId

_EXTENSION = ".md"
_WIKI = "wiki"
_TRASH = ".corbeille"
_EXCLUDED = ".*.tmp\n.*.envoi\n.obsidian/\n"
_SEPARATOR = "\x1f"
_VERSION_ID = re.compile(r"[0-9a-f]{40}")


class GitHistory:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._lock = threading.Lock()  # une seule écriture git à la fois

    def record(self, workspace: str, author: str, message: str, pages: Sequence[PageId] | None = None) -> str | None:
        """Enregistre l'état du workspace comme une version ; None s'il n'a pas changé. Avec pages, seuls leurs
        fichiers, leurs pièces jointes et la corbeille sont vérifiés, pas tout le workspace."""
        with self._lock:
            if not self._ensure_repository(workspace):
                return None
            if pages is None:
                self._git(workspace, "add", "-A")
            else:
                self._stage(workspace, pages)
            committed = self._run(
                workspace, ("commit", "-q", "--no-verify", f"--author={author} <wiki@local>", "-m", message), check=False
            )
            if committed.returncode != 0:
                if "nothing" in committed.stdout or "no changes" in committed.stdout:
                    return None  # rien n'a changé
                raise subprocess.CalledProcessError(committed.returncode, "git commit", committed.stdout, committed.stderr)
            return self._head(workspace)

    def _stage(self, workspace: str, pages: Sequence[PageId]) -> None:
        """Deux appels à git, quelle que soit la taille du workspace : retirer ce qui a pu disparaître (page,
        pièces jointes, corbeille), puis ajouter ce qui est sur le disque."""
        directory = self._dir(workspace)
        present, maybe_gone = [], []
        for page in pages:
            page_file = _page_path(page)
            (present if (directory / page_file).is_file() else maybe_gone).append(f":(literal){page_file}")
            folder = "/".join(page.segments)
            # Pièces jointes : dans le dossier de la page (ses pages enfants sont signalées à part).
            maybe_gone += [f":(glob){_glob_escape(folder)}/*", f":(exclude,glob){_glob_escape(folder)}/*{_EXTENSION}"]
            if (directory / folder).is_dir():
                present += [
                    f":(literal){folder}/{entry.name}" for entry in (directory / folder).iterdir()
                    if entry.is_file() and entry.suffix != _EXTENSION and not _is_excluded(entry.name)
                ]
        (present if (directory / _TRASH).is_dir() else maybe_gone).append(_TRASH)  # une page y passe
        self._git(workspace, "rm", "-r", "--cached", "-q", "--ignore-unmatch", "--", *maybe_gone)
        if present:
            self._git(workspace, "add", "-A", "--", *present)

    def _head(self, workspace: str) -> str:
        """L'identifiant de la dernière version, lu dans le dépôt sans relancer git."""
        git_dir = self._dir(workspace) / ".git"
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref: ") and (git_dir / head[5:]).is_file():
            return (git_dir / head[5:]).read_text(encoding="utf-8").strip()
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
        """Crée le dépôt du workspace s'il manque ; False si le workspace est suivi par un autre dépôt git :
        pas de dépôt imbriqué, pas d'historique. Un workspace ignoré par l'autre dépôt (le dépôt du code
        ignore les siens) a le sien."""
        directory = self._dir(workspace)
        if (directory / ".git").is_dir():
            return True
        inside = subprocess.run(
            ["git", "-C", str(directory), "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True
        )
        ignored = subprocess.run(["git", "-C", str(directory), "check-ignore", "-q", "."], capture_output=True)
        if inside.returncode == 0 and ignored.returncode != 0:
            return False
        self._git(workspace, "init", "-q")
        (directory / ".git/info").mkdir(parents=True, exist_ok=True)
        (directory / ".git/info/exclude").write_text(_EXCLUDED, encoding="utf-8")
        return True

    def _dir(self, workspace: str) -> Path:
        return self._root / workspace / _WIKI

    def _git(self, workspace: str, *args: str) -> str:
        return self._run(workspace, args, check=True).stdout

    def _run(self, workspace: str, args: tuple[str, ...], check: bool) -> subprocess.CompletedProcess:
        # Messages de git en anglais quelle que soit la langue de la machine : « nothing to commit » est reconnu.
        environment = {**os.environ, "GIT_COMMITTER_NAME": "Wiki", "GIT_COMMITTER_EMAIL": "wiki@local", "LC_ALL": "C"}
        return subprocess.run(
            ["git", "-C", str(self._dir(workspace)), "-c", "core.quotepath=false", *args],
            capture_output=True, text=True, check=check, env=environment,
        )


def _glob_escape(path: str) -> str:
    return "".join(f"[{c}]" if c in "*?[]" else c for c in path)


def _is_excluded(name: str) -> bool:
    """Fichiers temporaires du wiki (voir _EXCLUDED)."""
    return name.startswith(".") and (name.endswith(".tmp") or name.endswith(".envoi"))


def _page_path(page_id: PageId) -> str:
    return "/".join(page_id.segments) + _EXTENSION

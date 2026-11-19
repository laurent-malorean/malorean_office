"""Les contrôles lancés avant chaque commit (git, core.hooksPath = .githooks) : rien n'est commité si l'analyse du code
ou les tests rapides (dont ceux de l'interface, sans navigateur) échouent."""

import os
import subprocess
from pathlib import Path

HOOK = Path(__file__).parents[1] / ".githooks" / "pre-commit"


def test_the_checks_run_before_each_commit():
    assert HOOK.is_file() and os.access(HOOK, os.X_OK)
    script = HOOK.read_text(encoding="utf-8")
    assert "ruff check" in script and "pytest -m 'not navigateur'" in script


def test_the_checks_stop_the_commit_when_something_fails(tmp_path):
    """Le script s'arrête au premier échec (set -e) : son code de sortie refuse le commit."""
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "uv").write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
    (fake_bin / "uv").chmod(0o755)

    done = subprocess.run([str(HOOK)], env={**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}"}, capture_output=True)

    assert done.returncode != 0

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


def run_hook(tmp_path, env=None, git_config=None):
    """Le script avec un faux « uv » qui note ses appels ; rend les appels."""
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir(parents=True)
    calls = tmp_path / "appels.txt"
    (fake_bin / "uv").write_text(f'#!/bin/sh\necho "$*" >> {calls}\n', encoding="utf-8")
    (fake_bin / "uv").chmod(0o755)
    if git_config is not None:  # le réglage de la machine, quel qu'il soit vraiment
        (fake_bin / "git").write_text(
            "#!/bin/sh\n"
            f'if [ "$1" = "config" ]; then echo "{git_config}"; exit 0; fi\n'
            'exec /usr/bin/git "$@"\n', encoding="utf-8")
        (fake_bin / "git").chmod(0o755)
    subprocess.run([str(HOOK)], env={**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}", **(env or {})}, check=True)
    return calls.read_text(encoding="utf-8").splitlines()


def test_the_browser_tests_run_only_when_asked(tmp_path):
    """Les tests dans le navigateur (plus d'une minute) : seulement sur demande, pour ce commit ou pour la machine."""
    assert not any("-m navigateur" in call for call in run_hook(tmp_path / "défaut", env={"WIKI_NAVIGATEUR": ""}, git_config=""))
    assert any("-m navigateur" in call for call in run_hook(tmp_path / "ce-commit", env={"WIKI_NAVIGATEUR": "1"}, git_config=""))
    assert not any("-m navigateur" in call for call in run_hook(tmp_path / "pas-ce-commit", env={"WIKI_NAVIGATEUR": "0"}, git_config="true"))
    assert any("-m navigateur" in call for call in run_hook(tmp_path / "machine", env={"WIKI_NAVIGATEUR": ""}, git_config="true"))


def test_the_complexity_limits_are_checked_before_each_commit():
    script = HOOK.read_text(encoding="utf-8")
    assert "C901" in script and "PLR0912" in script and "PLR0913" in script


def test_the_complexity_limits_are_the_ones_of_the_quality_guide():
    config = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert "max-complexity = 10" in config and "max-args = 7" in config and "max-branches = 12" in config

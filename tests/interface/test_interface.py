"""Les tests de la logique de l'interface (modules de web/ qui ne touchent pas à l'écran), sans navigateur : lancés
avec Node (node --test), sans outil de construction, et joués avec le reste des tests."""

import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent


@pytest.mark.skipif(shutil.which("node") is None, reason="Node n'est pas installé")
def test_the_logic_of_the_interface():
    done = subprocess.run(["node", "--test", *sorted(str(p) for p in HERE.glob("*.test.mjs"))], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr

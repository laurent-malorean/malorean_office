"""Le wiki s'ouvre sans réseau : le navigateur garde tous les fichiers de l'interface (web/sw.js, liste SHELL). Un
module ajouté à web/ et oublié dans cette liste manquerait hors connexion : ce test le dit."""

import re
from pathlib import Path

WEB = Path(__file__).parents[2] / "web"


def test_every_file_of_the_interface_is_kept_for_offline_use():
    listed = set(re.findall(r'"([^"]+)"', re.search(r"const SHELL = \[(.*?)\];", (WEB / "sw.js").read_text(), re.S)[1]))
    files = {p.name for p in WEB.iterdir() if p.is_file() and p.name != "sw.js" and not p.name.startswith(".")}

    assert listed == files | {"./"}

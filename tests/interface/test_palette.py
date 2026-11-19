"""Les 20 couleurs des projets : le serveur (la palette du domaine) et l'interface (web/crm-colors.js) disent les mêmes,
dans le même ordre."""

import re
from pathlib import Path

from wiki.domain.crm import PROJECT_COLORS

PALETTE = Path(__file__).parents[2] / "web" / "crm-colors.js"


def test_the_interface_has_a_shade_for_each_color_of_the_server_in_the_same_order():
    source = PALETTE.read_text(encoding="utf-8")
    names = re.findall(r'^\s+(\w+):\s*"#[0-9a-f]{6}",?\s*$', source, re.MULTILINE)

    assert tuple(names) == PROJECT_COLORS

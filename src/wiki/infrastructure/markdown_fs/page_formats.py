"""Le format de chaque type de page : comment son fichier se lit (read : le fichier → son contenu) et s'écrit (write :
le fichier et le nouveau contenu → le nouveau fichier, en-tête gardé). Un nouveau type de page inscrit ici son format."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from wiki.domain.crm import ACTION_TYPE, CRM_TYPE, PERSON_TYPE, PROJECT_TYPE
from wiki.domain.kanban import CARD_TYPE, KANBAN_TYPE
from wiki.domain.mindmap import MINDMAP_TYPE
from wiki.infrastructure.markdown_fs.crm_format import (
    action_file, career_file, project_file, read_action, read_career, read_project, read_steps, steps_file,
)
from wiki.infrastructure.markdown_fs.kanban_format import board_file, card_file, read_board, read_card
from wiki.infrastructure.markdown_fs.mindmap_format import mindmap_file, read_mindmap


@dataclass(frozen=True)
class PageFormat:
    read: Callable[[str], Any]
    write: Callable[[str, Any], str]


PAGE_FORMATS: dict[str, PageFormat] = {
    KANBAN_TYPE: PageFormat(read_board, board_file),  # ses colonnes
    CARD_TYPE: PageFormat(read_card, card_file),
    MINDMAP_TYPE: PageFormat(read_mindmap, mindmap_file),
    ACTION_TYPE: PageFormat(read_action, action_file),
    PERSON_TYPE: PageFormat(read_career, career_file),  # son entreprise et son parcours
    PROJECT_TYPE: PageFormat(read_project, project_file),  # son titre et sa couleur
    CRM_TYPE: PageFormat(read_steps, steps_file),  # ses étapes
}

"""MindMapping, un outil du workspace à côté du wiki : sa page est un fichier Markdown,

    <racine>/<workspace>/mindmapping/<nom du workspace en kebab-case>.md
"""

from __future__ import annotations

from pathlib import Path

from wiki.domain.model import Page, PageId, page_name
from wiki.infrastructure.markdown_fs.repository import _read_page

MINDMAPPING = "mindmapping"


class FileMindMaps:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def read(self, workspace: str) -> Page | None:
        """La page du MindMapping du workspace ; None s'il n'en a pas encore."""
        path = self._root / self.location(workspace)
        if not path.is_file() or not path.resolve().is_relative_to(self._root):
            return None
        return _read_page(path, PageId((page_name(workspace),)))

    def location(self, workspace: str) -> str:
        """Le fichier de la page, depuis la racine des workspaces."""
        return f"{workspace}/{MINDMAPPING}/{page_name(workspace)}.md"

"""Les pages d'un type (Kanban, carte mentale…) : tout leur contenu dans leur fichier, lu et écrit dans le format
inscrit pour leur type (page_formats.py)."""

from __future__ import annotations

from typing import Any

from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs import page_formats
from wiki.infrastructure.markdown_fs.files import WikiFiles, _version


class TypedPageFiles(WikiFiles):
    def typed_of(self, page_type: str, markdown: str) -> Any:
        return page_formats.PAGE_FORMATS[page_type].read(markdown)

    def typed_text(self, page_type: str, content: Any) -> str:
        return page_formats.PAGE_FORMATS[page_type].write("", content)

    def read_typed(self, workspace: str, page_id: PageId, page_type: str) -> tuple[Any, str]:
        raw = self._page_file(workspace, page_id).read_bytes()
        return page_formats.PAGE_FORMATS[page_type].read(raw.decode("utf-8")), _version(raw)

    def write_typed(self, workspace: str, page_id: PageId, page_type: str, content: Any, expected_version: str) -> str:
        write = page_formats.PAGE_FORMATS[page_type].write
        return self._rewrite(workspace, page_id, expected_version, lambda text: write(text, content)).version

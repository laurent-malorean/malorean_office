"""Les pages d'un type (Kanban, carte mentale) : tout leur contenu dans leur fichier, lu et écrit dans leur format."""

from __future__ import annotations

from wiki.domain.kanban import Board
from wiki.domain.mindmap import MindMap
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.files import WikiFiles, _version
from wiki.infrastructure.markdown_fs.kanban_format import board_file, read_board
from wiki.infrastructure.markdown_fs.mindmap_format import mindmap_file, read_mindmap


class TypedPageFiles(WikiFiles):
    def board_of(self, markdown: str) -> Board:
        return read_board(markdown)

    def read_board(self, workspace: str, page_id: PageId) -> tuple[Board, str]:
        raw = self._page_file(workspace, page_id).read_bytes()
        return read_board(raw.decode("utf-8")), _version(raw)

    def write_board(self, workspace: str, page_id: PageId, board: Board, expected_version: str) -> str:
        return self._rewrite(workspace, page_id, expected_version, lambda text: board_file(text, board)).version

    def read_mindmap(self, workspace: str, page_id: PageId) -> tuple[MindMap, str]:
        raw = self._page_file(workspace, page_id).read_bytes()
        return read_mindmap(raw.decode("utf-8")), _version(raw)

    def write_mindmap(self, workspace: str, page_id: PageId, mindmap: MindMap, expected_version: str) -> str:
        return self._rewrite(workspace, page_id, expected_version, lambda text: mindmap_file(text, mindmap)).version

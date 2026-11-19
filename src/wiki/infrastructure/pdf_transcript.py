"""PDF → Markdown, avec pymupdf4llm.

Deux modes, mesurés sur un PDF de 15 pages (Mac) :
- léger (par défaut) : analyse de la taille du texte ; ~200 Mo de mémoire au plus ; retrouve peu de titres ;
- avec le modèle de mise en page (ONNX) : bien meilleurs titres, mais ~500 Mo de mémoire au plus,
  risqué sur un Raspberry Pi 3 (1 Go) : à activer seulement si la machine le supporte (WIKI_PDF_LAYOUT=1).
Jamais de reconnaissance de caractères (OCR) : trop lente sur un Pi ; un PDF scanné ne donne donc rien.
"""

from __future__ import annotations

import contextlib
import io
from pathlib import Path

from markdown_it import MarkdownIt

# Le transcript est rangé sous « ## Transcript » : ses titres descendent de deux niveaux (5 au plus).
_SHIFT = 2
_MAX_LEVEL = 5
_md = MarkdownIt("commonmark")


class PdfTranscriber:
    def __init__(self, layout_model: bool = False) -> None:
        self._layout_model = layout_model

    def transcribe(self, path: Path) -> str:
        # Bibliothèque lourde (modèle ONNX) : chargée à la première transcription, pas au démarrage du wiki.
        import pymupdf
        import pymupdf4llm

        pymupdf4llm.use_layout(self._layout_model)
        options = {"use_ocr": False} if self._layout_model else {}
        # La bibliothèque écrit ses messages de travail sur la sortie : on les garde hors du journal du wiki.
        with pymupdf.open(path) as document, contextlib.redirect_stdout(io.StringIO()):
            markdown = pymupdf4llm.to_markdown(document, show_progress=False, **options)
        return nest_headings(markdown)


def nest_headings(markdown: str) -> str:
    """Descend les titres de deux niveaux ; le code n'est pas touché."""
    lines = markdown.split("\n")
    for token in _md.parse(markdown):
        if token.type == "heading_open" and token.markup.startswith("#") and token.map:
            n = token.map[0]
            level = min(len(token.markup) + _SHIFT, _MAX_LEVEL)
            lines[n] = "#" * level + lines[n].lstrip()[len(token.markup):]
    return "\n".join(lines)

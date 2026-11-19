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
import subprocess
import sys
from pathlib import Path

from markdown_it import MarkdownIt

# Le transcript est rangé sous « ## Transcript » : ses titres descendent de deux niveaux (5 au plus).
_SHIFT = 2
_MAX_LEVEL = 5
_md = MarkdownIt("commonmark")


class TranscriptionFailed(Exception):
    pass


class PdfTranscriber:
    """La transcription se fait dans un programme à part : la bibliothèque y prend sa mémoire et la rend toute
    en s'arrêtant (chargée dans le wiki, elle y en garderait ~150 Mo jusqu'à son arrêt)."""

    def __init__(self, layout_model: bool = False) -> None:
        self._layout_model = layout_model

    def transcribe(self, path: Path) -> str:
        command = [sys.executable, "-m", __name__, str(path)] + (["--mise-en-page"] if self._layout_model else [])
        done = subprocess.run(command, capture_output=True)
        if done.returncode != 0:
            errors = done.stderr.decode("utf-8", "replace").strip().splitlines()
            raise TranscriptionFailed(errors[-1] if errors else "transcription impossible")
        return done.stdout.decode("utf-8")


def _transcribe_here(path: Path, layout_model: bool) -> str:
    import pymupdf
    import pymupdf4llm

    pymupdf4llm.use_layout(layout_model)
    options = {"use_ocr": False} if layout_model else {}
    # La bibliothèque écrit ses messages de travail sur la sortie : on les garde hors du résultat.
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


if __name__ == "__main__":
    sys.stdout.buffer.write(_transcribe_here(Path(sys.argv[1]), "--mise-en-page" in sys.argv[2:]).encode("utf-8"))

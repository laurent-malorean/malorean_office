import sys
from pathlib import Path

import pymupdf
import pytest

from wiki.infrastructure.pdf_transcript import PdfTranscriber, nest_headings


def make_pdf(path: Path, pages: list[list[tuple[str, int]]]) -> Path:
    document = pymupdf.open()
    for lines in pages:
        page = document.new_page()
        y = 72
        for text, size in lines:
            page.insert_text((72, y), text, fontsize=size)
            y += size * 2
    document.save(path)
    return path


@pytest.mark.parametrize("layout_model", [False, True])
def test_a_pdf_becomes_markdown_with_its_text_in_order(tmp_path, layout_model):
    pdf = make_pdf(tmp_path / "doc.pdf", [[("Introduction", 24), ("Premier paragraphe du document.", 11)],
                                          [("Suite", 24), ("Deuxième page.", 11)]])

    markdown = PdfTranscriber(layout_model).transcribe(pdf)

    for text in ("Introduction", "Premier paragraphe du document.", "Suite", "Deuxième page."):
        assert text in markdown
    assert markdown.index("Premier") < markdown.index("Deuxième")


def test_a_pdf_without_text_gives_nothing(tmp_path):
    pdf = make_pdf(tmp_path / "vide.pdf", [[]])

    assert PdfTranscriber().transcribe(pdf).strip() == ""


def test_a_broken_file_is_an_error(tmp_path):
    broken = tmp_path / "casse.pdf"
    broken.write_bytes(b"%PDF-1.7 pas vraiment")

    with pytest.raises(Exception):
        PdfTranscriber().transcribe(broken)


def test_the_heavy_library_stays_out_of_the_wiki_memory(tmp_path, monkeypatch):
    """Chargée dans le wiki, elle y garde ~150 Mo jusqu'à son arrêt ; dans un programme à part, tout est rendu."""
    monkeypatch.delitem(sys.modules, "pymupdf4llm", raising=False)
    pdf = make_pdf(tmp_path / "doc.pdf", [[("Bonjour", 11)]])

    assert "Bonjour" in PdfTranscriber().transcribe(pdf)
    assert "pymupdf4llm" not in sys.modules


def test_headings_move_under_the_transcript_section():
    markdown = "# Titre\n\n## Partie\n\n#### Détail\n\nTexte avec # dièse.\n\n```\n# pas un titre\n```\n"

    assert nest_headings(markdown) == (
        "### Titre\n\n#### Partie\n\n##### Détail\n\nTexte avec # dièse.\n\n```\n# pas un titre\n```\n"
    )

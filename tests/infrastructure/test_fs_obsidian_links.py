"""Liens Obsidian : lus dans le Markdown, résolus vers la page (ou la pièce jointe) la plus proche, comptés dans les
pages qui pointent ici, et toujours justes après un déplacement."""

import os
from pathlib import Path

import pytest

from wiki.domain.model import ExternalLink, FileLink, PageId, PageLink, Paragraph, Span
from wiki.infrastructure.markdown_fs.markdown_parser import parse_blocks
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

RESOLVED = ExternalLink("resolu")


def parsed(markdown: str) -> tuple[tuple[Span, ...], list[tuple[str, bool]]]:
    asked: list[tuple[str, bool]] = []

    def resolve_name(name: str, embed: bool):
        asked.append((name, embed))
        return None if name == "Inconnue" else RESOLVED

    (paragraph,) = parse_blocks(markdown, resolve_name=resolve_name)
    return paragraph.spans, asked


# --- Lecture du Markdown ---


def test_a_name_between_double_brackets_is_a_link_showing_the_name():
    spans, asked = parsed("Voir [[Note]].")
    assert spans == (Span("Voir "), Span("Note", link=RESOLVED), Span("."))
    assert asked == [("Note", False)]


def test_the_text_after_a_vertical_bar_is_shown_instead_of_the_name():
    spans, asked = parsed("[[livre/Note|ma note]]")
    assert spans == (Span("ma note", link=RESOLVED),)
    assert asked == [("livre/Note", False)]


def test_a_section_is_shown_after_the_name_and_does_not_change_the_page():
    spans, asked = parsed("[[Note#Plan]]")
    assert spans == (Span("Note > Plan", link=RESOLVED),)
    assert asked == [("Note", False)]


def test_an_embedded_file_is_a_link_showing_its_name_whatever_its_size():
    spans, asked = parsed("![[photo.png|300]]")
    assert spans == (Span("photo.png", link=RESOLVED),)
    assert asked == [("photo.png", True)]


def test_a_name_that_designates_nothing_stays_its_text():
    spans, _ = parsed("[[Inconnue]]")
    assert spans == (Span("Inconnue"),)


def test_double_brackets_in_code_stay_code():
    spans, asked = parsed("`[[Note]]`")
    assert [span.text for span in spans] == ["[[Note]]"] and asked == []


def test_without_a_name_resolver_the_markdown_is_kept_as_written():
    (paragraph,) = parse_blocks("Voir [[Note]].")
    assert paragraph == Paragraph((Span("Voir [[Note]]."),))


# --- Dans le workspace ---


def page(root: Path, path: str, body: str = "") -> None:
    file = root / "doc" / "wiki" / f"{path}.md"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(f"---\ntitle: {path.rsplit('/', 1)[-1]}\n---\n{body}", encoding="utf-8")
    os.utime(file, (1_000_000_000, 1_000_000_000))  # écrit il y a longtemps : ce qu'on en a tiré est gardé


@pytest.fixture
def root(tmp_path: Path) -> Path:
    page(tmp_path, "accueil", "[livre](accueil/livre.md) [autre](accueil/autre.md)\n")
    page(tmp_path, "accueil/livre", "Voir [[Note]] et ![[photo.png]].\n")
    page(tmp_path, "accueil/livre/Note")
    page(tmp_path, "accueil/autre")
    page(tmp_path, "accueil/autre/Note")
    (tmp_path / "doc/wiki/accueil/livre/photo.png").write_bytes(b"png")
    return tmp_path


@pytest.fixture
def repo(root: Path) -> FileSystemWorkspaceRepository:
    return FileSystemWorkspaceRepository(root)


def links(repo, path: str) -> list:
    return [span.link for block in repo.get_page("doc", PageId.parse(path)).blocks for span in getattr(block, "spans", ()) if span.link]


def titles(pages) -> list[str]:
    return [str(p.id) for p in pages]


def test_an_obsidian_link_leads_to_the_closest_page_and_an_embed_to_the_attachment(repo):
    assert links(repo, "accueil/livre") == [PageLink(PageId.parse("accueil/livre/Note")), FileLink("accueil/livre/photo.png")]


def test_an_obsidian_link_counts_among_the_pages_linking_here(repo):
    assert titles(repo.linking_to("doc", PageId.parse("accueil/livre/Note"))) == ["accueil/livre"]
    assert repo.linking_to("doc", PageId.parse("accueil/autre/Note")) == []


def test_a_page_created_closer_afterwards_is_the_one_designated(root, repo):
    page(root, "accueil/x", "[[Truc]]\n")
    assert links(repo, "accueil/x") == [PageLink(PageId.parse("accueil/x/Truc"))]  # cassé : aucune page Truc
    assert not repo.page_exists("doc", PageId.parse("accueil/x/Truc"))
    assert repo.linking_to("doc", PageId.parse("accueil/autre/Truc")) == []  # l'index des liens est déjà lu

    page(root, "accueil/autre/Truc")
    assert links(repo, "accueil/x") == [PageLink(PageId.parse("accueil/autre/Truc"))]
    assert titles(repo.linking_to("doc", PageId.parse("accueil/autre/Truc"))) == ["accueil/x"]


def test_a_link_by_name_still_leads_to_a_moved_page(repo):
    repo.move_page("doc", PageId.parse("accueil/autre"), PageId.parse("accueil/livre"))
    page_x = PageId.parse("accueil/livre/autre/Note")
    assert repo.page_exists("doc", page_x)
    assert links(repo, "accueil/livre")[0] == PageLink(PageId.parse("accueil/livre/Note"))


def test_a_link_written_with_the_full_path_is_rewritten_when_its_page_moves(root, repo):
    page(root, "accueil/x", "[[accueil/autre/Note|la note]] et [[Note]], [[accueil/autre.md]], ![[accueil/autre/plan.png]]\n\n`[[accueil/autre]]`\n")
    repo.move_page("doc", PageId.parse("accueil/autre"), PageId.parse("accueil/livre"))

    text = (root / "doc/wiki/accueil/x.md").read_text(encoding="utf-8")
    assert "[[accueil/livre/autre/Note|la note]] et [[Note]], [[accueil/livre/autre.md]], ![[accueil/livre/autre/plan.png]]" in text
    assert "`[[accueil/autre]]`" in text  # du code : pas un lien
    assert links(repo, "accueil/x")[0] == PageLink(PageId.parse("accueil/livre/autre/Note"))


def test_markdown_about_to_be_written_reads_obsidian_links_too(repo):
    (paragraph,) = repo.blocks_of("doc", PageId.parse("accueil/livre"), "Voir [[Note]].")
    assert paragraph.spans[1].link == PageLink(PageId.parse("accueil/livre/Note"))

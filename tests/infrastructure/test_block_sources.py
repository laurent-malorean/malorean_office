from pathlib import Path

import pytest

from wiki.domain.model import LinkDefinitions
from wiki.infrastructure.markdown_fs.markdown_parser import parse_document, split_front_matter
from wiki.infrastructure.markdown_fs.markdown_writer import assemble

# Jeu de données figé des tests (copie des exemples) : ne dépend pas des pages en cours d'écriture.
EXAMPLES = sorted(Path(__file__).parents[1].joinpath("donnees").rglob("*.md"))


def sources(markdown: str) -> tuple[str, ...]:
    return parse_document(markdown)[1]


def test_each_top_level_block_keeps_its_markdown():
    assert sources("# Titre\n\nUn **paragraphe**\nsur deux lignes.\n\n---\n\n```py\nx = 1\n```") == (
        "# Titre",
        "Un **paragraphe**\nsur deux lignes.",
        "---",
        "```py\nx = 1\n```",
    )


def test_each_list_item_is_a_block_with_its_nested_items():
    assert sources("- a\n  - a1\n  - a2\n- b\n\n1. un\n2. deux") == ("- a\n  - a1\n  - a2", "- b", "1. un", "2. deux")


def test_checkbox_children_become_separate_blocks():
    assert sources("- [ ] tâche\n  - détail\n  - autre") == ("- [ ] tâche", "- détail", "- autre")


def test_indented_code_keeps_its_indentation():
    assert sources("    code") == ("    code",)


def test_unsupported_block_keeps_its_markdown():
    assert sources("<div>\nx\n</div>") == ("<div>\nx\n</div>",)


def test_blocks_and_sources_have_the_same_length():
    blocks, chunks = parse_document("- [ ] t\n  - d\n\n> [!note] n\n> corps\n\ntexte")
    assert len(blocks) == len(chunks)


def test_assemble_separates_blocks_with_a_blank_line():
    assert assemble(("# T", "a", "b")) == "# T\n\na\n\nb\n"


def test_assemble_keeps_items_of_the_same_list_together():
    assert assemble(("- a", "- [ ] b", "- c\n  - c1", "texte")) == "- a\n- [ ] b\n- c\n  - c1\n\ntexte\n"


def test_assemble_separates_bullets_from_numbered_items():
    assert assemble(("- a", "1. b")) == "- a\n\n1. b\n"


def test_assemble_renumbers_numbered_items_in_order():
    assert assemble(("3. c", "1. a", "texte", "7) x", "2) y")) == "1. c\n2. a\n\ntexte\n\n1) x\n2) y\n"


def test_assemble_nothing_is_an_empty_page():
    assert assemble(()) == ""


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_reassembling_a_page_gives_back_the_same_blocks(path):
    _, body = split_front_matter(path.read_text(encoding="utf-8"))
    blocks, chunks = parse_document(body)

    assert parse_document(assemble(chunks))[0] == blocks


def test_link_reference_definitions_are_kept_as_a_block():
    markdown = "Voir [la doc][1].\n\n[1]: https://example.com\n[2]: https://example.org\n\nFin."
    blocks, chunks = parse_document(markdown)

    assert chunks == ("Voir [la doc][1].", "[1]: https://example.com\n[2]: https://example.org", "Fin.")
    assert blocks[0].spans[1].link.url == "https://example.com"
    assert blocks[1] == LinkDefinitions("[1]: https://example.com\n[2]: https://example.org")
    assert assemble(chunks) == markdown + "\n"

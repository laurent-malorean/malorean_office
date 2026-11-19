from wiki.domain.model import Mark, Paragraph, Span
from wiki.infrastructure.markdown_fs.markdown_parser import parse_blocks, split_front_matter

B = frozenset({Mark.BOLD})
I = frozenset({Mark.ITALIC})
BI = frozenset({Mark.BOLD, Mark.ITALIC})


def test_empty_document_has_no_block():
    assert parse_blocks("") == ()


def test_plain_paragraphs_are_separated_by_blank_lines():
    assert parse_blocks("Premier.\n\nSecond.") == (
        Paragraph((Span("Premier."),)),
        Paragraph((Span("Second."),)),
    )


def test_soft_line_break_inside_a_paragraph_becomes_a_space():
    assert parse_blocks("une\nphrase") == (Paragraph((Span("une phrase"),)),)


def test_bold_and_italic_become_marks():
    assert parse_blocks("a **gras** et *italique*") == (
        Paragraph((Span("a "), Span("gras", B), Span(" et "), Span("italique", I))),
    )


def test_nested_marks_accumulate():
    assert parse_blocks("**gras *et italique***") == (
        Paragraph((Span("gras ", B), Span("et italique", BI))),
    )


def test_unsupported_block_is_kept_as_raw_text_paragraph():
    source = "Avant.\n\n- un\n- deux\n\nAprès."

    assert parse_blocks(source) == (
        Paragraph((Span("Avant."),)),
        Paragraph((Span("- un\n- deux"),)),
        Paragraph((Span("Après."),)),
    )


def test_unsupported_heading_is_kept_as_raw_text_paragraph():
    assert parse_blocks("# Titre") == (Paragraph((Span("# Titre"),)),)


def test_unsupported_inline_element_keeps_its_text():
    assert parse_blocks("voir [la doc](https://x.y) et `code`") == (
        Paragraph((Span("voir la doc et code"),)),
    )


def test_adjacent_text_with_same_marks_is_merged():
    assert parse_blocks("**a** *b*c") == (
        Paragraph((Span("a", B), Span(" "), Span("b", I), Span("c"))),
    )


def test_front_matter_is_split_from_body():
    meta, body = split_front_matter("---\ntitle: Glossaire métier\n---\nTexte.")

    assert meta == {"title": "Glossaire métier"}
    assert body == "Texte."


def test_document_without_front_matter_has_empty_meta():
    assert split_front_matter("Texte.") == ({}, "Texte.")


def test_invalid_front_matter_is_ignored():
    meta, body = split_front_matter("---\ntitle: [oups\n---\nTexte.")

    assert meta == {}
    assert body == "Texte."

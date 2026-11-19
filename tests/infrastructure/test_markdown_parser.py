from wiki.domain.model import BulletItem, Heading, Mark, NumberedItem, Paragraph, Span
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
    source = "Avant.\n\n<div>\nbrut\n</div>\n\nAprès."

    assert parse_blocks(source) == (
        Paragraph((Span("Avant."),)),
        Paragraph((Span("<div>\nbrut\n</div>"),)),
        Paragraph((Span("Après."),)),
    )


def test_headings_level_1_to_5_become_heading_blocks():
    assert parse_blocks("# Un\n\n## Deux\n\n##### Cinq") == (
        Heading(1, (Span("Un"),)),
        Heading(2, (Span("Deux"),)),
        Heading(5, (Span("Cinq"),)),
    )


def test_heading_keeps_inline_marks():
    assert parse_blocks("## Le **cœur** du sujet") == (
        Heading(2, (Span("Le "), Span("cœur", B), Span(" du sujet"))),
    )


def test_heading_level_6_is_not_supported_and_kept_as_raw_text():
    assert parse_blocks("###### Six") == (Paragraph((Span("###### Six"),)),)


def test_setext_heading_is_recognised():
    assert parse_blocks("Titre\n=====") == (Heading(1, (Span("Titre"),)),)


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


def test_each_bullet_is_a_block():
    assert parse_blocks("- un\n- **deux**") == (
        BulletItem((Span("un"),)),
        BulletItem((Span("deux", B),)),
    )


def test_each_numbered_item_is_a_block():
    assert parse_blocks("1. un\n2. deux") == (
        NumberedItem((Span("un"),)),
        NumberedItem((Span("deux"),)),
    )


def test_list_items_contain_nested_bullets_and_numbered_items():
    source = "- parent\n  - enfant\n    1. petit-enfant\n- suivant"

    assert parse_blocks(source) == (
        BulletItem(
            (Span("parent"),),
            (BulletItem((Span("enfant"),), (NumberedItem((Span("petit-enfant"),)),)),),
        ),
        BulletItem((Span("suivant"),)),
    )


def test_list_item_with_several_paragraphs_keeps_them_on_separate_lines():
    assert parse_blocks("- premier\n\n  second") == (BulletItem((Span("premier\nsecond"),)),)


def test_unsupported_content_inside_a_list_item_is_kept_as_raw_text():
    assert parse_blocks("- item\n\n  <div>x</div>") == (BulletItem((Span("item\n<div>x</div>"),)),)


def test_empty_list_item():
    assert parse_blocks("-") == (BulletItem(()),)

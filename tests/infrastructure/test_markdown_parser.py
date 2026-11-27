import pytest


from wiki.domain.model import BulletItem, Callout, ColumnMarker, ExternalLink, CodeBlock, Divider, Heading, Mark, NumberedItem, Paragraph, Quote, Span, Table, Todo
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


def test_soft_line_break_inside_a_paragraph_is_kept_as_in_obsidian():
    assert parse_blocks("id: OUT00011\nStatut: en cours") == (Paragraph((Span("id: OUT00011\nStatut: en cours"),)),)


def test_soft_line_break_inside_a_list_item_or_a_quote_is_kept():
    assert parse_blocks("- une\n  suite") == (BulletItem((Span("une\nsuite"),)),)
    assert parse_blocks("> une\n> suite") == (Quote((Span("une\nsuite"),)),)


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
    assert parse_blocks("une ![image](i.png) ici") == (Paragraph((Span("une image ici"),)),)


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


def test_task_items_become_checkboxes():
    assert parse_blocks("- [ ] à faire\n- [x] **fait**\n- [X] fait aussi") == (
        Todo(False, (Span("à faire"),)),
        Todo(True, (Span("fait", B),)),
        Todo(True, (Span("fait aussi"),)),
    )


def test_empty_checkbox():
    assert parse_blocks("- [ ]") == (Todo(False, ()),)


def test_checkbox_mixed_with_bullets():
    assert parse_blocks("- puce\n- [ ] case") == (BulletItem((Span("puce"),)), Todo(False, (Span("case"),)))


def test_checkbox_contains_no_block_its_children_follow_it():
    assert parse_blocks("- [ ] case\n  - sous-puce") == (
        Todo(False, (Span("case"),)),
        BulletItem((Span("sous-puce"),)),
    )


def test_brackets_without_space_are_not_a_checkbox():
    assert parse_blocks("- [lien]") == (BulletItem((Span("[lien]"),)),)


def test_quote():
    assert parse_blocks("> une *citation*\n> sur deux lignes") == (
        Quote((Span("une "), Span("citation", I), Span("\nsur deux lignes"))),
    )


def test_quote_with_several_paragraphs():
    assert parse_blocks("> un\n>\n> deux") == (Quote((Span("un\ndeux"),)),)


def test_horizontal_rule_is_a_divider():
    assert parse_blocks("avant\n\n---\n\naprès") == (
        Paragraph((Span("avant"),)),
        Divider(),
        Paragraph((Span("après"),)),
    )


def test_fenced_code_block_ignores_language():
    assert parse_blocks("```python\nx = 1\n\ny = 2\n```") == (CodeBlock("x = 1\n\ny = 2"),)


def test_indented_code_block():
    assert parse_blocks("    code indenté") == (CodeBlock("code indenté"),)


def test_callout_with_type_title_and_body():
    assert parse_blocks("> [!warning] Attention **ici**\n> Le corps du *callout*.") == (
        Callout(
            "warning",
            (Span("Attention "), Span("ici", B)),
            (Paragraph((Span("Le corps du "), Span("callout", I), Span("."))),),
        ),
    )


def test_callout_without_title_is_titled_with_its_type_like_obsidian():
    assert parse_blocks("> [!tip]\n> Corps.") == (Callout("tip", (Span("Tip"),), (Paragraph((Span("Corps."),)),)),)


@pytest.mark.parametrize(
    ("written", "kind", "title"),
    [("error", "danger", "Error"), ("FAQ", "question", "Faq"), ("NOTE", "note", "Note"), ("inconnu", "note", "Inconnu")],
)
def test_default_title_is_the_type_as_written_capitalized(written, kind, title):
    assert parse_blocks(f"> [!{written}]") == (Callout(kind, (Span(title),), ()),)


def test_callout_without_body():
    assert parse_blocks("> [!note] Seulement un titre") == (Callout("note", (Span("Seulement un titre"),), ()),)


def test_callout_type_is_case_insensitive_and_aliases_are_resolved():
    blocks = parse_blocks("> [!SUMMARY]\n> a\n\n> [!error]\n> b\n\n> [!faq]\n> c")

    assert [b.kind for b in blocks] == ["abstract", "danger", "question"]


def test_unknown_callout_type_falls_back_to_note():
    assert parse_blocks("> [!inconnu] T")[0].kind == "note"


@pytest.mark.parametrize(("marker", "folded"), [("", None), ("+", False), ("-", True)])
def test_foldable_callouts(marker, folded):
    assert parse_blocks(f"> [!info]{marker} Titre\n> Corps.")[0].folded is folded


def test_callout_keeps_line_breaks():
    assert parse_blocks("> [!note] Titre\n> un\n> **deux**\n> trois")[0].blocks == (
        Paragraph((Span("un\n"), Span("deux", B), Span("\ntrois"))),
    )


def test_callout_with_several_paragraphs():
    assert parse_blocks("> [!note]\n> un\n>\n> deux\n> trois")[0].blocks == (
        Paragraph((Span("un"),)),
        Paragraph((Span("deux\ntrois"),)),
    )


def test_callout_body_holds_any_block_like_obsidian():
    source = (
        "> [!example] Tout\n"
        "> Texte.\n"
        ">\n"
        "> - puce\n"
        ">   - sous-puce\n"
        "> 1. un\n"
        ">\n"
        "> - [x] fait\n"
        ">\n"
        "> ## Titre\n"
        ">\n"
        "> ```\n"
        "> code\n"
        "> ```\n"
        ">\n"
        "> > [!danger]\n"
        "> > Imbriqué.\n"
        ">\n"
        "> ---"
    )
    assert parse_blocks(source)[0].blocks == (
        Paragraph((Span("Texte."),)),
        BulletItem((Span("puce"),), (BulletItem((Span("sous-puce"),)),)),
        NumberedItem((Span("un"),)),
        Todo(True, (Span("fait"),)),
        Heading(2, (Span("Titre"),)),
        CodeBlock("code"),
        Callout("danger", (Span("Danger"),), (Paragraph((Span("Imbriqué."),)),)),
        Divider(),
    )


S = frozenset({Mark.STRIKE})
C = frozenset({Mark.CODE})


def test_strikethrough_and_inline_code_become_marks():
    assert parse_blocks("~~barré~~ et `code`") == (
        Paragraph((Span("barré", S), Span(" et "), Span("code", C))),
    )


def test_external_link():
    assert parse_blocks("voir [la **doc**](https://x.y/a?b=1)") == (
        Paragraph(
            (
                Span("voir "),
                Span("la ", link=ExternalLink("https://x.y/a?b=1")),
                Span("doc", B, link=ExternalLink("https://x.y/a?b=1")),
            )
        ),
    )


def test_autolink_and_mailto():
    assert parse_blocks("<https://x.y> [écrire](mailto:a@b.c)") == (
        Paragraph(
            (
                Span("https://x.y", link=ExternalLink("https://x.y")),
                Span(" "),
                Span("écrire", link=ExternalLink("mailto:a@b.c")),
            )
        ),
    )


def test_unsafe_or_unknown_link_scheme_is_never_a_link():
    (paragraph,) = parse_blocks("[clic](javascript:alert(1)) [ftp](ftp://x) [data](data:text/html,x)")

    assert all(span.link is None for span in paragraph.spans)


def test_relative_link_without_resolver_is_plain_text():
    assert parse_blocks("[page](autre.md)") == (Paragraph((Span("page"),)),)


def test_relative_links_go_through_the_resolver():
    found = []

    def resolver(href):
        found.append(href)
        return ExternalLink("resolu")

    assert parse_blocks("[page](autre.md)", resolve_link=resolver) == (
        Paragraph((Span("page", link=ExternalLink("resolu")),)),
    )
    assert found == ["autre.md"]


def test_a_non_breaking_space_alone_is_an_empty_line():
    assert parse_blocks("Avant.\n\n&nbsp;\n\nAprès.") == (
        Paragraph((Span("Avant."),)),
        Paragraph((Span(" "),)),
        Paragraph((Span("Après."),)),
    )


def test_column_markers_are_blocks_of_their_own():
    source = ":::colonnes\n\n::: colonne Début mois\n\n- [ ] a\n\n::: colonne Fin mois\n\n:::"
    assert parse_blocks(source) == (
        ColumnMarker("start"),
        ColumnMarker("column", "Début mois"),
        Todo(False, (Span("a"),)),
        ColumnMarker("column", "Fin mois"),
        ColumnMarker("end"),
    )


def test_a_column_without_title_and_spaces_after_the_colons_are_accepted():
    assert parse_blocks(":::  colonnes\n\n:::colonne\n\n:::  ") == (
        ColumnMarker("start"),
        ColumnMarker("column", ""),
        ColumnMarker("end"),
    )


def test_a_text_that_only_starts_with_colons_stays_a_paragraph():
    assert parse_blocks("::: autre chose") == (Paragraph((Span("::: autre chose"),)),)


def test_markdown_table_is_a_table_with_its_alignments_and_formatting():
    source = "avant\n\n| Nom | Prix | Qté |\n|:---|---:|:---:|\n| **Pomme** | 2 | [site](https://x.fr) |\n| Poire | 3 |"
    table = parse_blocks(source)[1]
    assert table == Table(
        header=((Span("Nom"),), (Span("Prix"),), (Span("Qté"),)),
        rows=(
            ((Span("Pomme", B),), (Span("2"),), (Span("site", link=ExternalLink("https://x.fr")),)),
            ((Span("Poire"),), (Span("3"),), ()),
        ),
        aligns=("left", "right", "center"),
    )


def test_table_without_alignment_and_right_after_a_paragraph_line():
    assert parse_blocks("| A | B |\n|---|---|\n| 1 | 2 |") == (
        Table(header=((Span("A"),), (Span("B"),)), rows=(((Span("1"),), (Span("2"),)),), aligns=("", "")),
    )


def test_table_keeps_its_source_chunk():
    from wiki.infrastructure.markdown_fs.markdown_parser import parse_document

    source = "| A | B |\n|---|---|\n| 1 | 2 |\n\nsuite"
    _, chunks = parse_document(source)
    assert chunks == ("| A | B |\n|---|---|\n| 1 | 2 |", "suite")

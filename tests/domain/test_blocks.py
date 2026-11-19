import pytest

from wiki.domain.model import (
    CALLOUT_KINDS,
    BulletItem,
    Callout,
    ExternalLink,
    Heading,
    NumberedItem,
    PageId,
    PageLink,
    Paragraph,
    Span,
    InvalidTitle,
    callout_kind,
    clean_title,
    page_links,
    order_children,
    PageSummary,
    page_name,
)


@pytest.mark.parametrize("level", [1, 5])
def test_heading_levels_go_from_1_to_5(level):
    assert Heading(level, (Span("x"),)).level == level


@pytest.mark.parametrize("level", [0, 6])
def test_heading_level_outside_1_to_5_is_rejected(level):
    with pytest.raises(ValueError):
        Heading(level, (Span("x"),))


def test_callout_kinds_follow_obsidian():
    assert set(CALLOUT_KINDS) == {
        "note", "abstract", "info", "todo", "tip", "success", "question",
        "warning", "failure", "danger", "bug", "example", "quote",
    }


def test_callout_aliases_resolve_to_a_kind():
    assert callout_kind("Hint") == "tip"
    assert callout_kind("caution") == "warning"
    assert callout_kind("cite") == "quote"
    assert callout_kind("nimporte") == "note"


def test_page_links_are_collected_from_all_blocks():
    a, b, c, d = (PageId.parse(x) for x in ("accueil/a", "accueil/b", "accueil/c", "accueil/d"))
    blocks = (
        Paragraph((Span("x", link=PageLink(a)), Span("y", link=ExternalLink("https://z")))),
        BulletItem((Span("p"),), (NumberedItem((Span("n", link=PageLink(b)),)),)),
        Callout(
            "note",
            (Span("t", link=PageLink(c)),),
            (Callout("tip", (Span("Tip"),), (Paragraph((Span("u", link=PageLink(d)),)),)),),
        ),
    )

    assert page_links(blocks) == {a, b, c, d}


def test_title_is_trimmed_and_single_line():
    assert clean_title("  Mon   titre \n suite ") == "Mon titre suite"


def test_empty_title_is_refused():
    with pytest.raises(InvalidTitle):
        clean_title("   \n ")


@pytest.mark.parametrize(
    ("title", "name"),
    [
        ("Glossaire métier", "glossaire-metier"),
        ("  L'API : routes & accès !  ", "l-api-routes-acces"),
        ("Œuvre Æther Straße", "oeuvre-aether-strasse"),
        ("Version 2.0", "version-2-0"),
    ],
)
def test_name_is_derived_from_the_title(title, name):
    assert page_name(title) == name


def test_titles_differing_only_by_case_accents_or_punctuation_give_the_same_name():
    assert page_name("Glossaire Métier") == page_name("glossaire metier !")


def test_title_without_any_letter_or_digit_cannot_give_a_name():
    with pytest.raises(InvalidTitle):
        page_name("!!! ???")


def _summary(page_id: str, title: str) -> PageSummary:
    return PageSummary(PageId.parse(page_id), title)


def _link_to(page_id: str) -> Paragraph:
    return Paragraph((Span(page_id, link=PageLink(PageId.parse(page_id))),))


def test_children_follow_the_order_of_the_links_in_their_parent():
    children = [_summary("a/b", "B"), _summary("a/c", "C"), _summary("a/z", "Z")]
    blocks = (_link_to("a/z"), Paragraph((Span("texte"),)), BulletItem((), (BulletItem(_link_to("a/c").spans),)))

    assert order_children(children, blocks) == [_summary("a/z", "Z"), _summary("a/c", "C"), _summary("a/b", "B")]


def test_children_without_link_come_last_in_alphabetical_order():
    children = [_summary("a/x", "x"), _summary("a/b", "B"), _summary("a/m", "M")]
    blocks = (_link_to("a/m"), _link_to("ailleurs"), _link_to("a/m"))

    assert order_children(children, blocks) == [_summary("a/m", "M"), _summary("a/b", "B"), _summary("a/x", "x")]

from wiki.domain.model import CodeBlock, Heading, LinkDefinitions, Page, PageId, Paragraph, Span, Table
from wiki.domain.search import match_page, normalize, query_words


def page(title: str, *texts: str) -> Page:
    return Page(PageId.parse("accueil/x"), title, tuple(Paragraph((Span(t),)) for t in texts))


def test_normalize_ignores_case_and_accents_and_keeps_length():
    assert normalize("Été Œuvre ÇA") == "ete œuvre ca"
    assert len(normalize("Ééé")) == 3


def test_query_words():
    assert query_words("  Glossaire   MÉTIER ") == ["glossaire", "metier"]
    assert query_words("   ") == []


def test_page_matches_when_all_words_are_present_anywhere():
    assert match_page(page("Glossaire", "le métier"), ["glossaire", "metier"])
    assert match_page(page("Accueil", "Glossaire du métier"), ["metier", "glossaire"])
    assert not match_page(page("Glossaire", "rien"), ["glossaire", "metier"])


def test_title_matches_rank_before_content_matches():
    in_title = match_page(page("Architecture", "texte"), ["architecture"])
    in_content = match_page(page("Accueil", "architecture architecture architecture"), ["architecture"])

    assert in_title.score > in_content.score


def test_more_occurrences_rank_higher():
    once = match_page(page("A", "api"), ["api"])
    thrice = match_page(page("B", "api api api"), ["api"])

    assert thrice.score > once.score


def test_snippet_shows_the_text_around_the_first_match():
    long_text = "début " * 30 + "le mot Cherché est ici " + "fin " * 30
    result = match_page(page("Titre", long_text), ["cherche"])

    assert "Cherché" in result.snippet
    assert result.snippet.startswith("…") and result.snippet.endswith("…")
    assert len(result.snippet) < 150


def test_snippet_when_only_the_title_matches_is_the_beginning_of_the_text():
    assert match_page(page("Architecture", "Le système."), ["architecture"]).snippet == "Le système."


def test_all_text_is_searched_including_headings_and_code():
    p = Page(PageId.parse("accueil/x"), "T", (Heading(2, (Span("Partie"),)), CodeBlock("def fonction(): pass")))

    assert match_page(p, ["partie", "fonction"])


def test_link_addresses_written_apart_are_not_searched():
    defined = Page(PageId.parse("accueil/x"), "X", (Paragraph((Span("Voir la doc."),)), LinkDefinitions("[1]: https://example.com")))

    assert match_page(defined, ["example"]) is None


def test_a_text_already_folded_is_not_folded_again():
    from wiki.domain.model import PageId, PageSummary, PageText
    from wiki.domain.search import match_text

    page = PageText(PageSummary(PageId.parse("a"), "Été"), "Brûlant", folded_title="ete", folded_text="brulant")

    match = match_text(page, ["brulant"])

    assert match is not None and match.snippet == "Brûlant"


def test_the_words_found_are_marked_in_the_text_without_case_or_accents():
    from wiki.domain.search import marked

    assert marked("Été brûlant, été", ["ete"]) == [("Été", True), (" brûlant, ", False), ("été", True)]
    assert marked("Rien", ["x"]) == [("Rien", False)]
    assert marked("", ["x"]) == []


def test_page_text_reads_the_cells_of_a_table():
    from wiki.domain.model import page_text

    table = Table(header=((Span("Nom"),), (Span("Prix"),)), rows=(((Span("Pomme"),), (Span("deux"),)),), aligns=("", ""))
    assert page_text((table,)) == "Nom Prix Pomme deux"

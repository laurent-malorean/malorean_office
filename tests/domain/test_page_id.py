import pytest

from wiki.domain.model import InvalidPageId, PageId


def test_parse_and_format_roundtrip():
    page_id = PageId.parse("accueil/architecture/api")

    assert page_id.segments == ("accueil", "architecture", "api")
    assert str(page_id) == "accueil/architecture/api"


def test_main_page_has_no_parent():
    assert PageId.parse("accueil").parent is None


def test_parent_is_the_page_it_was_created_from():
    assert PageId.parse("accueil/architecture/api").parent == PageId.parse("accueil/architecture")


def test_lineage_goes_from_main_page_to_current_page():
    lineage = PageId.parse("accueil/architecture/api").lineage

    assert [str(p) for p in lineage] == ["accueil", "accueil/architecture", "accueil/architecture/api"]


def test_child_appends_a_segment():
    assert PageId.parse("accueil").child("glossaire") == PageId.parse("accueil/glossaire")


@pytest.mark.parametrize(
    "raw",
    ["", "/", "accueil//api", "../secret", "accueil/..", "accueil/.cache", "a\\b"],
)
def test_rejects_ids_that_cannot_designate_a_page(raw):
    with pytest.raises(InvalidPageId):
        PageId.parse(raw)

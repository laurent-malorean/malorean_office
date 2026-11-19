"""Les types de page (carte mentale, CRM…) : un registre, et des règles communes à tous les types. Ajouter un type,
c'est le décrire et l'inscrire au registre ; ses règles s'appliquent alors sans rien changer d'autre."""

import pytest

from wiki.domain import page_types
from wiki.domain.model import InvalidProperty, Page, PageHasNoSubPages, PageId, PageType, Property
from wiki.domain.page_types import check_can_have_sub_pages, check_editable_property, page_type_of


def page(kind: str = "") -> Page:
    properties = (Property("type", kind),) if kind else ()
    return Page(PageId.parse("accueil/x"), "X", (), properties=properties)


def test_the_registry_knows_the_mindmaps_but_no_longer_the_kanbans():
    assert page_type_of(page("mindmapping")).label == "une carte mentale"
    assert page_type_of(page("kanban")) is None  # le type Kanban est retiré : le CRM le remplace
    assert page_type_of(page()) is None


def test_a_page_of_a_type_has_no_sub_pages():
    with pytest.raises(PageHasNoSubPages, match="« X » est une carte mentale : elle n'a pas de sous-pages"):
        check_can_have_sub_pages(page("mindmapping"))
    with pytest.raises(PageHasNoSubPages, match="« X » est une page « inconnu » : elle n'a pas de sous-pages"):
        check_can_have_sub_pages(page("inconnu"))
    check_can_have_sub_pages(page())


def test_a_property_kept_by_the_type_of_the_page_is_not_changed_by_hand():
    with pytest.raises(InvalidProperty, match="racines"):
        check_editable_property(page("mindmapping"), "racines")
    check_editable_property(page("kanban"), "racines")
    check_editable_property(page(), "racines")


def test_a_new_type_only_needs_to_be_registered(monkeypatch):
    agenda = PageType("agenda", "un agenda", {"jours": "« jours » se change dans l'agenda"})
    monkeypatch.setitem(page_types.PAGE_TYPES, "agenda", agenda)

    assert page_type_of(page("agenda")) is agenda
    with pytest.raises(PageHasNoSubPages, match="est un agenda"):
        check_can_have_sub_pages(page("agenda"))
    with pytest.raises(InvalidProperty, match="se change dans l'agenda"):
        check_editable_property(page("agenda"), "jours")

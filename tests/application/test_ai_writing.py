"""Écriture par une IA : les liens écrits avec le chemin d'une page sont corrigés, les liens vers des pages
absentes sont signalés dans la réponse.

Convention du stockage de test : un lien juste s'écrit avec l'identifiant de la page (« accueil/glossaire ») ;
« /accueil/glossaire » tient lieu de lien mal écrit, que le stockage corrige.
"""

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.ports import VersionConflict
from wiki.application.ai_writing import (
    AppendToPage,
    CreatePageAtEnd,
    ReadPage,
    RenamePageNow,
    ReplacePage,
    ReplaceSection,
)
from wiki.application.reading import GetPageSource, OpenPage
from wiki.domain.editing import SectionNotFound
from wiki.domain.model import PageId

ACCUEIL = PageId.parse("accueil")
WRITTEN = "Voir [le glossaire](/accueil/glossaire) et [l'absente](accueil/absente)."
FIXED = "Voir [le glossaire](accueil/glossaire) et [l'absente](accueil/absente)."


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.add_page("doc", "accueil/glossaire", "Glossaire")
    repo.set_chunks("doc", "accueil", ("Bienvenue.",))
    return repo


def check_links(result):
    assert result.links.fixed == (("/accueil/glossaire", "accueil/glossaire"),)
    assert result.links.broken == ("accueil/absente",)


def test_appended_links_are_fixed_and_broken_ones_reported(repo):
    result = AppendToPage(repo)("doc", ACCUEIL, WRITTEN)

    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources == ("Bienvenue.", FIXED)
    assert result.version == OpenPage(repo)("doc", ACCUEIL).page.version
    check_links(result)


def test_links_of_a_replaced_page_are_fixed_and_broken_ones_reported(repo):
    version = OpenPage(repo)("doc", ACCUEIL).page.version

    result = ReplacePage(repo)("doc", ACCUEIL, WRITTEN, version)

    assert GetPageSource(repo)("doc", ACCUEIL).markdown == FIXED
    assert result.version == GetPageSource(repo)("doc", ACCUEIL).version
    check_links(result)


def test_a_replaced_page_must_not_have_changed_meanwhile(repo):
    with pytest.raises(VersionConflict):
        ReplacePage(repo)("doc", ACCUEIL, WRITTEN, "perimee")


def test_links_of_a_new_page_are_fixed_and_broken_ones_reported(repo):
    result = CreatePageAtEnd(repo)("doc", ACCUEIL, "Notes", WRITTEN)

    assert result.page.id == PageId.parse("accueil/notes")
    assert GetPageSource(repo)("doc", result.page.id).markdown == FIXED
    check_links(result)


# --- Sous-page rangée sous un titre de la page parente ---


def test_a_new_page_can_be_linked_at_the_end_of_a_section(repo):
    repo.set_chunks("doc", "accueil", ("Intro.", "## FR", "[Texte 1](accueil/texte-1)", "## EN"))

    CreatePageAtEnd(repo)("doc", ACCUEIL, "Texte 2", section="FR")

    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources == (
        "Intro.", "## FR", "[Texte 1](accueil/texte-1)", "[Texte 2](accueil/texte-2)", "## EN",
    )


def test_a_missing_section_creates_nothing(repo):
    with pytest.raises(SectionNotFound):
        CreatePageAtEnd(repo)("doc", ACCUEIL, "Texte 2", section="JP")
    assert not repo.page_exists("doc", PageId.parse("accueil/texte-2"))


# --- Lecture par une IA : liens à corriger et sous-pages sans lien ---


def test_reading_a_page_reports_its_links_to_fix_and_its_unlinked_children(repo):
    repo.add_page("doc", "accueil/tomy", "TOmy")
    repo.set_chunks("doc", "accueil", (WRITTEN, "[Glossaire](accueil/glossaire)"))

    reading = ReadPage(repo)("doc", ACCUEIL)

    assert reading.links.fixed == (("/accueil/glossaire", "accueil/glossaire"),)
    assert reading.links.broken == ("accueil/absente",)
    assert "TOmy" in [c.title for c in reading.view.unlinked_children]
    assert reading.source.markdown == f"{WRITTEN}\n\n[Glossaire](accueil/glossaire)"  # la lecture ne change rien


# --- Modifier une seule section ; ajouter sous un titre ---

SECTIONS = ("Intro.", "## FR", "Ancien texte.", "## EN", "Old text.")


def test_only_the_content_of_one_section_is_replaced(repo):
    repo.set_chunks("doc", "accueil", SECTIONS)

    result = ReplaceSection(repo)("doc", ACCUEIL, "FR", "Voir [le glossaire](/accueil/glossaire).")

    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources == (
        "Intro.", "## FR", "Voir [le glossaire](accueil/glossaire).", "## EN", "Old text.",
    )
    assert result.links.fixed == (("/accueil/glossaire", "accueil/glossaire"),)
    assert result.removed == ("Ancien texte.",)


def test_a_missing_section_changes_nothing(repo):
    repo.set_chunks("doc", "accueil", SECTIONS)

    with pytest.raises(SectionNotFound):
        ReplaceSection(repo)("doc", ACCUEIL, "JP", "x")
    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources == SECTIONS


def test_markdown_can_be_appended_under_a_heading(repo):
    repo.set_chunks("doc", "accueil", SECTIONS)

    AppendToPage(repo)("doc", ACCUEIL, "Suite.", section="FR")

    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources == (
        "Intro.", "## FR", "Ancien texte.", "Suite.", "## EN", "Old text.",
    )


# --- Ce qu'une réécriture fait perdre : blocs disparus, sous-pages qui ne sont plus liées ---


def test_a_rewrite_reports_the_removed_blocks_and_the_sub_pages_it_unlinks(repo):
    repo.set_chunks("doc", "accueil", ("Intro.", "> [!note] Tommy est un gentil chien.", "[Glossaire](accueil/glossaire)"))
    version = OpenPage(repo)("doc", ACCUEIL).page.version

    result = ReplacePage(repo)("doc", ACCUEIL, "Intro.\n\nNouveau.", version)

    assert result.removed == ("> [!note] Tommy est un gentil chien.", "[Glossaire](accueil/glossaire)")
    assert [c.title for c in result.unlinked] == ["Glossaire"]


def test_a_long_removed_block_is_shortened(repo):
    repo.set_chunks("doc", "accueil", ("x" * 200,))
    version = OpenPage(repo)("doc", ACCUEIL).page.version

    result = ReplacePage(repo)("doc", ACCUEIL, "Nouveau.", version)

    assert result.removed == ("x" * 80 + "…",)


# --- Renommer, sur la version du moment ---


def test_a_page_is_renamed_and_keeps_its_place(repo):
    RenamePageNow(repo)("doc", PageId.parse("accueil/glossaire"), "  Lexique  ")

    assert OpenPage(repo)("doc", PageId.parse("accueil/glossaire")).page.title == "Lexique"

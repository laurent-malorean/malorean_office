import pytest

from wiki.domain.model import FileLink, PageId, PageLink
from wiki.infrastructure.markdown_fs.page_links import (
    unlink,
    file_href,
    fix_links,
    page_href,
    rebase_links,
    resolve_href,
    resolve_page_href,
)

ARCHI = PageId.parse("accueil/architecture")


@pytest.mark.parametrize(
    ("href", "target"),
    [
        ("architecture/api.md", "accueil/architecture/api"),  # enfant
        ("glossaire.md", "accueil/glossaire"),  # sœur
        ("./glossaire.md", "accueil/glossaire"),
        ("../accueil.md", "accueil"),  # parent
        ("architecture/api.md#routes", "accueil/architecture/api"),  # ancre ignorée
        ("glossaire-m%C3%A9tier.md", "accueil/glossaire-métier"),  # encodage
        ("/accueil/glossaire.md", "accueil/glossaire"),  # depuis la racine du workspace
    ],
)
def test_relative_markdown_paths_resolve_to_pages(href, target):
    assert resolve_page_href(ARCHI, href) == PageLink(PageId.parse(target))


@pytest.mark.parametrize("href", ["../../hors.md", "image.png", "dossier/", "", "#ancre", "architecture/.cache.md"])
def test_paths_that_cannot_designate_a_page_are_not_links(href):
    assert resolve_page_href(ARCHI, href) is None


def test_page_href_is_relative_to_the_linking_page():
    assert page_href(ARCHI, PageId.parse("accueil/architecture/api")) == "architecture/api.md"
    assert page_href(ARCHI, PageId.parse("accueil/glossaire")) == "glossaire.md"
    assert page_href(ARCHI, PageId.parse("accueil")) == "../accueil.md"


def test_page_href_roundtrip():
    for target in ["accueil", "accueil/glossaire", "accueil/architecture/api/routes"]:
        target_id = PageId.parse(target)
        assert resolve_page_href(ARCHI, page_href(ARCHI, target_id)) == PageLink(target_id)


def test_rebasing_links_leaves_every_kind_of_code_untouched():
    from wiki.infrastructure.markdown_fs.page_links import rebase_links

    old, new = PageId.parse("accueil/a/b"), PageId.parse("accueil/b")
    markdown = (
        "[G](../glossaire.md) et `[G](../glossaire.md)` et ``[G](../glossaire.md)``\n\n"
        "    [G](../glossaire.md)\n\n"
        "````\n```\n[G](../glossaire.md)\n````\n\n"
        "~~~\n```\n[G](../glossaire.md)\n~~~\n\n"
        "- puce\n\n    [G](../glossaire.md)\n"
    )

    assert rebase_links(markdown, old, new, (old, new)) == markdown.replace(
        "[G](../glossaire.md) et", "[G](glossaire.md) et", 1
    ).replace("- puce\n\n    [G](../glossaire.md)", "- puce\n\n    [G](glossaire.md)")


def test_rebasing_keeps_absolute_links_absolute_and_follows_the_moved_pages():
    from wiki.infrastructure.markdown_fs.page_links import rebase_links

    old, new = PageId.parse("accueil/a/b"), PageId.parse("accueil/b")
    markdown = "[C](/accueil/a/b/c.md) [G](/accueil/glossaire.md)"

    assert rebase_links(markdown, old, new, (old, new)) == "[C](/accueil/b/c.md) [G](/accueil/glossaire.md)"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("``voir [doc](../a.md) puis `x`", "``voir [doc](a.md) puis `x`"),  # `` sans fermeture : pas du code
        ("\\`[doc](../a.md)`", "\\`[doc](a.md)`"),  # accent grave échappé : pas du code
        ("`` [doc](../a.md) ` ``", "`` [doc](../a.md) ` ``"),  # code fermé par `` : intact
    ],
)
def test_rebasing_recognises_code_in_a_line_like_the_display(line, expected):
    from wiki.infrastructure.markdown_fs.page_links import rebase_links

    old, new = PageId.parse("accueil/a/b"), PageId.parse("accueil/b")

    assert rebase_links(line, old, new, (old, new)) == expected


def test_rebasing_leaves_code_running_over_two_lines_untouched():
    from wiki.infrastructure.markdown_fs.page_links import rebase_links

    old, new = PageId.parse("accueil/a/b"), PageId.parse("accueil/b")
    markdown = "exemple `voir\n[x](../a.md)` fin\n\n`seul\n\n[y](../a.md)`"

    assert rebase_links(markdown, old, new, (old, new)) == "exemple `voir\n[x](../a.md)` fin\n\n`seul\n\n[y](a.md)`"


@pytest.mark.parametrize(
    ("markdown", "expected"),
    [
        ("[Doc](<../ma page.md>)", "[Doc](<ma%20page.md>)"),  # adresse entre chevrons
        ("[Doc](../notes(2024).md)", "[Doc](notes%282024%29.md)"),  # parenthèses dans l'adresse
        ("[1]: <../a.md>", "[1]: <a.md>"),  # définition entre chevrons
        ("> [1]: ../a.md", "> [1]: a.md"),  # définition dans une citation
        ('[Doc](../a.md "Titre")', '[Doc](a.md "Titre")'),  # avec un titre
    ],
)
def test_rebasing_recognises_every_form_of_link(markdown, expected):
    from wiki.infrastructure.markdown_fs.page_links import rebase_links

    old, new = PageId.parse("accueil/a/b"), PageId.parse("accueil/b")

    assert rebase_links(markdown, old, new, (old, new)) == expected


def test_rebasing_keeps_the_query_and_the_anchor_of_a_link():
    from wiki.infrastructure.markdown_fs.page_links import rebase_links

    old, new = PageId.parse("accueil/a/b"), PageId.parse("accueil/b")

    assert rebase_links("[x](../a.md?v=2#s)", old, new, (old, new)) == "[x](a.md?v=2#s)"


# --- Liens vers des fichiers joints ---


@pytest.mark.parametrize(
    ("href", "path"),
    [
        ("architecture/rapport%201.pdf", "accueil/architecture/rapport 1.pdf"),
        ("../logo.png", "logo.png"),
        ("/accueil/photo.JPG", "accueil/photo.JPG"),
        ("architecture/photo.png?v=2#x", "accueil/architecture/photo.png"),
    ],
)
def test_relative_paths_that_are_not_pages_resolve_to_files(href, path):
    assert resolve_href(PageId.parse("accueil/glossaire"), href) == FileLink(path)


@pytest.mark.parametrize("href", ["", "#titre", "../../trop-haut.pdf", "dossier/", ".cache/x.pdf"])
def test_paths_that_cannot_designate_a_file_are_not_links(href):
    assert resolve_href(PageId.parse("accueil/glossaire"), href) is None


def test_pages_still_resolve_to_pages():
    assert resolve_href(PageId.parse("accueil"), "accueil/glossaire.md") == PageLink(PageId.parse("accueil/glossaire"))


def test_file_href_is_relative_to_the_linking_page_and_encoded():
    assert file_href(PageId.parse("accueil/glossaire"), "accueil/glossaire/rapport 1.pdf") == "glossaire/rapport%201.pdf"
    assert file_href(PageId.parse("accueil"), "accueil/a.pdf") == "accueil/a.pdf"


def test_rebasing_follows_files_moved_with_the_page():
    old, new = PageId.parse("accueil/a/b"), PageId.parse("accueil/b")
    markdown = "[r.pdf](b/r.pdf) et [logo](../logo.png)"

    # Le fichier rangé avec la page la suit (même écriture) ; l'autre reste où il est (écriture recalculée).
    assert rebase_links(markdown, old, new, (old, new)) == "[r.pdf](b/r.pdf) et [logo](logo.png)"


# --- Liens écrits avec le chemin de la page dans le workspace (comme dans l'API) : corrigés ---

LIVRE = PageId.parse("accueil/livre2")
EXISTING = {PageId.parse(p) for p in ("accueil", "accueil/livre2", "accueil/livre2/texte-1", "accueil/flamenco")}


def fix(markdown, source=LIVRE):
    return fix_links(markdown, source, lambda page: page in EXISTING)


@pytest.mark.parametrize(
    ("href", "fixed"),
    [
        ("accueil/livre2/texte-1.md", "livre2/texte-1.md"),  # chemin dans le workspace, au lieu du lien relatif
        ("accueil/livre2/texte-1", "livre2/texte-1.md"),  # sans « .md »
        ("accueil/livre2/texte-1.md#suite", "livre2/texte-1.md#suite"),  # l'ancre reste
        ("accueil/flamenco.md", "flamenco.md"),
    ],
)
def test_a_link_written_with_the_page_path_is_fixed(href, fixed):
    result = fix(f"Voir [le texte]({href}).")

    assert result.markdown == f"Voir [le texte]({fixed})."
    assert result.fixed == ((href, fixed),)
    assert result.broken == ()


@pytest.mark.parametrize(
    "href",
    ["livre2/texte-1.md", "/accueil/livre2/texte-1.md", "../accueil.md", "https://exemple.org/a.md", "#ancre",
     "livre2/document.pdf", "mailto:a@b.fr"],
)
def test_a_right_link_or_a_link_to_something_else_is_kept(href):
    result = fix(f"[x]({href})")

    assert result.markdown == f"[x]({href})"
    assert result.fixed == () and result.broken == ()


def test_a_link_to_a_page_that_does_not_exist_is_reported():
    result = fix("[A](livre2/inconnu.md) et [B](accueil/livre2/texte-1.md)")

    assert result.markdown == "[A](livre2/inconnu.md) et [B](livre2/texte-1.md)"
    assert result.broken == ("livre2/inconnu.md",)


def test_links_in_code_are_left_alone():
    markdown = "`[x](accueil/flamenco.md)`\n\n```\n[x](accueil/flamenco.md)\n```"

    assert fix(markdown).markdown == markdown


# --- Liens vers des pages supprimées pour de bon ---

GONE = PageId.parse("accueil/architecture")


def gone(page: PageId) -> bool:
    return page == GONE or GONE in page.lineage


def test_a_paragraph_or_an_item_holding_only_a_link_to_a_gone_page_is_removed():
    markdown = "[Architecture](accueil/architecture.md)\n\n[Glossaire](accueil/glossaire.md)\n\n- [API](accueil/architecture/api.md)\n- Reste\n"

    assert unlink(markdown, PageId.parse("accueil"), gone) == "[Glossaire](accueil/glossaire.md)\n\n- Reste\n"


def test_a_link_inside_a_text_becomes_its_text():
    markdown = "Voir [l'architecture](architecture.md) et [le glossaire](glossaire.md).\n"

    assert unlink(markdown, PageId.parse("accueil/notes"), gone) == "Voir l'architecture et [le glossaire](glossaire.md).\n"


def test_code_and_links_to_living_pages_are_kept():
    markdown = "```\n[Architecture](accueil/architecture.md)\n```\n\n`[A](accueil/architecture.md)`\n\n[Ext](https://exemple.fr/architecture.md)\n"

    assert unlink(markdown, PageId.parse("accueil"), gone) == markdown

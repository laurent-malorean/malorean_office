from pathlib import Path

import pytest

from wiki.application.ports import AlreadyExists, PageNotFound, VersionConflict
from wiki.domain.mindmap import MINDMAP_TYPE, MindMap, Node, Root
from wiki.domain.model import PageId, Property, Workspace
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ACCUEIL = PageId.parse("accueil")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\ntags: [a]\n---\nBonjour.\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def repo(root: Path) -> FileSystemWorkspaceRepository:
    return FileSystemWorkspaceRepository(root)


def test_source_is_the_markdown_without_its_header(repo):
    source = repo.read_source("doc", ACCUEIL)

    assert source.markdown == "Bonjour.\n"
    assert source.version


def test_page_carries_the_same_version_as_its_source(repo):
    assert repo.get_page("doc", ACCUEIL).version == repo.read_source("doc", ACCUEIL).version


def test_writing_replaces_the_body_and_keeps_the_header(root, repo):
    version = repo.read_source("doc", ACCUEIL).version

    saved = repo.write_source("doc", ACCUEIL, "Nouveau **texte**.", version)

    assert (root / "doc/wiki/accueil.md").read_text(encoding="utf-8") == "---\ntitle: Accueil\ntags: [a]\n---\nNouveau **texte**.\n"
    assert saved.markdown == "Nouveau **texte**.\n"
    assert saved.version != version


def test_writing_a_file_without_header(root, repo):
    (root / "doc/wiki/accueil.md").write_text("Sans en-tête.", encoding="utf-8")
    version = repo.read_source("doc", ACCUEIL).version

    repo.write_source("doc", ACCUEIL, "Modifié.", version)

    assert (root / "doc/wiki/accueil.md").read_text(encoding="utf-8") == "Modifié.\n"


def test_writing_with_an_outdated_version_is_refused(repo):
    old = repo.read_source("doc", ACCUEIL).version
    repo.write_source("doc", ACCUEIL, "Premier.", old)

    with pytest.raises(VersionConflict):
        repo.write_source("doc", ACCUEIL, "Second.", old)


def test_a_change_made_outside_the_wiki_is_detected(root, repo):
    version = repo.read_source("doc", ACCUEIL).version
    (root / "doc/wiki/accueil.md").write_text("Modifié à la main.", encoding="utf-8")

    with pytest.raises(VersionConflict):
        repo.write_source("doc", ACCUEIL, "Écrasement.", version)
    assert (root / "doc/wiki/accueil.md").read_text(encoding="utf-8") == "Modifié à la main."


def test_writing_an_unknown_page(repo):
    with pytest.raises(PageNotFound):
        repo.write_source("doc", PageId.parse("accueil/absente"), "x", "v")


def read(root: Path) -> str:
    return (root / "doc/wiki/accueil.md").read_text(encoding="utf-8")


def test_writing_the_title_replaces_it_in_the_header_and_keeps_the_rest(root, repo):
    version = repo.read_source("doc", ACCUEIL).version

    repo.write_title("doc", ACCUEIL, "Page d'accueil : bienvenue", version)

    assert read(root) == "---\ntitle: 'Page d''accueil : bienvenue'\ntags: [a]\n---\nBonjour.\n"
    assert repo.get_page("doc", ACCUEIL).title == "Page d'accueil : bienvenue"


def test_writing_the_title_of_a_file_without_header_creates_one(root, repo):
    (root / "doc/wiki/accueil.md").write_text("Texte.\n", encoding="utf-8")
    version = repo.read_source("doc", ACCUEIL).version

    repo.write_title("doc", ACCUEIL, "Accueil", version)

    assert read(root) == "---\ntitle: Accueil\n---\nTexte.\n"


def test_writing_the_title_when_the_header_has_none(root, repo):
    (root / "doc/wiki/accueil.md").write_text("---\ntags: [a]\n---\nTexte.\n", encoding="utf-8")
    version = repo.read_source("doc", ACCUEIL).version

    repo.write_title("doc", ACCUEIL, "Accueil", version)

    assert read(root) == "---\ntitle: Accueil\ntags: [a]\n---\nTexte.\n"


def test_writing_the_title_keeps_the_file_name(root, repo):
    repo.write_title("doc", ACCUEIL, "Tout autre chose", repo.read_source("doc", ACCUEIL).version)

    assert (root / "doc/wiki/accueil.md").exists()


def test_writing_the_title_on_an_outdated_version_is_refused(repo):
    with pytest.raises(VersionConflict):
        repo.write_title("doc", ACCUEIL, "X", "perimee")


def test_create_workspace_creates_its_folder_and_main_page(root, repo):
    workspace = repo.create_workspace("mon-projet", "Mon projet")

    assert workspace == Workspace("mon-projet", PageId.parse("mon-projet"))
    assert (root / "mon-projet/wiki/mon-projet.md").read_text(encoding="utf-8") == "---\ntitle: Mon projet\n---\n"
    assert repo.get_page("mon-projet", PageId.parse("mon-projet")).title == "Mon projet"


def test_create_workspace_with_an_existing_name_is_refused(root, repo):
    (root / "Mon-Projet").mkdir()

    with pytest.raises(AlreadyExists):
        repo.create_workspace("mon-projet", "Mon projet")


def test_page_exposes_the_markdown_of_each_block(root, repo):
    (root / "doc/wiki/accueil.md").write_text("---\ntitle: A\n---\n# T\n\n- a\n- b\n", encoding="utf-8")

    assert repo.get_page("doc", ACCUEIL).block_sources == ("# T", "- a", "- b")


def test_write_blocks_reassembles_the_body_and_keeps_the_header(root, repo):
    version = repo.read_source("doc", ACCUEIL).version

    repo.write_blocks("doc", ACCUEIL, ("# T", "- a", "- b", "fin"), version)

    assert read(root) == "---\ntitle: Accueil\ntags: [a]\n---\n# T\n\n- a\n- b\n\nfin\n"


def test_write_blocks_on_an_outdated_version_is_refused(repo):
    with pytest.raises(VersionConflict):
        repo.write_blocks("doc", ACCUEIL, ("x",), "perimee")


def test_create_page_creates_the_file_under_its_parent(root, repo):
    repo.create_page("doc", PageId.parse("accueil/nouvelle"), "Nouvelle page")

    assert (root / "doc/wiki/accueil/nouvelle.md").read_text(encoding="utf-8") == "---\ntitle: Nouvelle page\n---\n"
    assert repo.list_children("doc", ACCUEIL)[0].title == "Nouvelle page"


def test_create_page_with_its_content_in_one_write(root, repo):
    repo.create_page("doc", PageId.parse("accueil/nouvelle"), "Nouvelle page", "\n## Section\n\nTexte.\n\n")

    assert (root / "doc/wiki/accueil/nouvelle.md").read_text(encoding="utf-8") == (
        "---\ntitle: Nouvelle page\n---\n## Section\n\nTexte.\n"
    )


def test_create_page_whose_name_is_taken_is_refused_whatever_the_case(root, repo):
    (root / "doc/wiki/accueil").mkdir()
    (root / "doc/wiki/accueil/Glossaire.md").write_text("x", encoding="utf-8")

    with pytest.raises(AlreadyExists):
        repo.create_page("doc", PageId.parse("accueil/glossaire"), "Glossaire")


def test_create_page_under_a_missing_parent_is_refused(repo):
    with pytest.raises(PageNotFound):
        repo.create_page("doc", PageId.parse("accueil/absente/fille"), "Fille")


def test_discard_page_removes_a_page_just_created(root, repo):
    repo.create_page("doc", PageId.parse("accueil/nouvelle"), "Nouvelle")

    repo.discard_page("doc", PageId.parse("accueil/nouvelle"))

    assert not (root / "doc/wiki/accueil").exists()


def test_link_markdown_is_relative_to_the_linking_page(repo):
    assert repo.link_markdown(ACCUEIL, PageId.parse("accueil/fille"), "Ma [fille]") == "[Ma \\[fille\\]](accueil/fille.md)"


# --- Propriétés ---


def test_a_page_carries_its_properties(repo):
    assert repo.get_page("doc", ACCUEIL).properties == (Property("tags", "a", editable=False),)


def test_writing_a_property_changes_only_its_line(root, repo):
    version = repo.read_source("doc", ACCUEIL).version

    source = repo.write_property("doc", ACCUEIL, "source", "https://exemple.org", version)

    assert (root / "doc/wiki/accueil.md").read_text(encoding="utf-8") == (
        "---\ntitle: Accueil\ntags: [a]\nsource: https://exemple.org\n---\nBonjour.\n"
    )
    assert source.version != version
    assert repo.get_page("doc", ACCUEIL).properties[-1] == Property("source", "https://exemple.org")


def test_removing_a_property(root, repo):
    version = repo.read_source("doc", ACCUEIL).version

    repo.write_property("doc", ACCUEIL, "tags", None, version)

    assert (root / "doc/wiki/accueil.md").read_text(encoding="utf-8") == "---\ntitle: Accueil\n---\nBonjour.\n"


def test_writing_a_property_on_an_outdated_version_is_refused(repo):
    with pytest.raises(VersionConflict):
        repo.write_property("doc", ACCUEIL, "source", "x", "perimee")


def test_create_page_with_its_properties(root, repo):
    repo.create_page("doc", PageId.parse("accueil/nouvelle"), "Nouvelle", "Texte.", {"source": "https://x.y"})

    assert (root / "doc/wiki/accueil/nouvelle.md").read_text(encoding="utf-8") == (
        "---\ntitle: Nouvelle\nsource: https://x.y\n---\nTexte.\n"
    )


# --- Cartes mentales ---


def test_a_mindmap_is_read_and_written_in_its_page_file(root, repo):
    (root / "doc/wiki/accueil.md").write_text("---\ntitle: Carte\ntype: mindmapping\n---\n", encoding="utf-8")
    empty, version = repo.read_typed("doc", PageId.parse("accueil"), MINDMAP_TYPE)
    mindmap = MindMap((Root(Node("Idée", (Node("Détail"),)), 10, 20),))

    new_version = repo.write_typed("doc", PageId.parse("accueil"), MINDMAP_TYPE, mindmap, version)

    assert empty == MindMap(())
    assert (root / "doc/wiki/accueil.md").read_text(encoding="utf-8") == (
        "---\ntitle: Carte\ntype: mindmapping\nracines: [{x: 10, y: 20}]\n---\n- Idée\n  - Détail\n"
    )
    assert repo.read_typed("doc", PageId.parse("accueil"), MINDMAP_TYPE) == (mindmap, new_version)
    with pytest.raises(VersionConflict):
        repo.write_typed("doc", PageId.parse("accueil"), MINDMAP_TYPE, MindMap(()), version)

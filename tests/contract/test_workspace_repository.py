"""Le faux stockage des tests (en mémoire) se comporte comme le vrai (fichiers Markdown) : chaque test est joué sur
les deux, en ne passant que par le port WorkspaceRepository. Un test des couches au-dessus qui passe avec le faux
passe donc aussi avec le vrai."""

import io

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.ports import (
    AlreadyExists,
    AttachmentNotFound,
    AttachmentTooLarge,
    PageNotFound,
    TrashEntryNotFound,
    VersionConflict,
    WorkspaceNotFound,
)
from wiki.domain.model import PageId
from wiki.domain.mindmap import MINDMAP_TYPE, MindMap, Node, Root
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

DOC = PageId.parse("doc")
ARCHI = PageId.parse("doc/architecture")
API = PageId.parse("doc/architecture/api")
NOTES = PageId.parse("doc/notes")


@pytest.fixture(params=["en mémoire", "fichiers"])
def repo(request, tmp_path):
    repository = InMemoryWorkspaceRepository() if request.param == "en mémoire" else FileSystemWorkspaceRepository(tmp_path)
    repository.create_workspace("doc", "Doc")
    repository.create_page("doc", ARCHI, "Architecture")
    repository.create_page("doc", API, "API")
    repository.create_page("doc", NOTES, "Notes")
    return repository


def titles(summaries):
    return [s.title for s in summaries]


def content(file):
    return file if isinstance(file, bytes) else file.read_bytes()


# --- Workspaces ---


def test_a_created_workspace_is_listed_with_its_main_page(repo):
    workspace = repo.get_workspace("doc")

    assert (workspace.name, workspace.main_page) == ("doc", DOC)
    assert [w.name for w in repo.list_workspaces()] == ["doc"]
    assert repo.get_page("doc", DOC).title == "Doc"


def test_an_existing_workspace_cannot_be_created_again(repo):
    with pytest.raises(AlreadyExists):
        repo.create_workspace("doc", "Encore")


def test_an_unknown_workspace_is_not_found(repo):
    with pytest.raises(WorkspaceNotFound):
        repo.get_workspace("inconnu")
    with pytest.raises(WorkspaceNotFound):
        repo.get_page("inconnu", DOC)


# --- Pages ---


def test_created_pages_are_children_of_their_parent(repo):
    assert titles(repo.list_children("doc", DOC)) == ["Architecture", "Notes"]
    assert repo.has_children("doc", ARCHI)
    assert not repo.has_children("doc", NOTES)
    assert repo.has_branches("doc", DOC)
    assert not repo.has_branches("doc", ARCHI)


def test_a_page_cannot_be_created_twice_nor_under_a_missing_parent(repo):
    with pytest.raises(AlreadyExists):
        repo.create_page("doc", NOTES, "Notes")
    with pytest.raises(PageNotFound):
        repo.create_page("doc", PageId.parse("doc/absente/enfant"), "Enfant")


def test_a_missing_page_is_not_found(repo):
    absent = PageId.parse("doc/absente")

    assert not repo.page_exists("doc", absent)
    with pytest.raises(PageNotFound):
        repo.get_page("doc", absent)
    with pytest.raises(PageNotFound):
        repo.read_source("doc", absent)


def test_a_page_is_created_with_its_text(repo):
    repo.create_page("doc", PageId.parse("doc/ecrite"), "Écrite", "Déjà du texte.")

    assert repo.read_source("doc", PageId.parse("doc/ecrite")).markdown.strip() == "Déjà du texte."


def test_a_discarded_page_is_gone(repo):
    repo.discard_page("doc", NOTES)

    assert not repo.page_exists("doc", NOTES)
    assert titles(repo.list_children("doc", DOC)) == ["Architecture"]


# --- Écrire, avec la version lue ---


def test_written_text_is_read_back_with_a_new_version(repo):
    before = repo.read_source("doc", NOTES)

    after = repo.write_source("doc", NOTES, "Un texte.", before.version)

    assert after.markdown.strip() == "Un texte."
    assert after.version != before.version
    assert repo.read_source("doc", NOTES) == after
    assert repo.get_page("doc", NOTES).version == after.version


def test_a_write_from_an_old_version_is_refused_and_changes_nothing(repo):
    old = repo.read_source("doc", NOTES).version
    repo.write_source("doc", NOTES, "Premier.", old)

    with pytest.raises(VersionConflict):
        repo.write_source("doc", NOTES, "Second.", old)
    assert repo.read_source("doc", NOTES).markdown.strip() == "Premier."


def test_written_blocks_are_the_page_blocks(repo):
    version = repo.read_source("doc", NOTES).version

    repo.write_blocks("doc", NOTES, ("Un.", "Deux."), version)

    assert repo.get_page("doc", NOTES).block_sources == ("Un.", "Deux.")


def test_a_new_title_changes_the_version(repo):
    version = repo.read_source("doc", NOTES).version

    after = repo.write_title("doc", NOTES, "Carnet", version)

    assert repo.get_page("doc", NOTES).title == "Carnet"
    assert after.version != version
    with pytest.raises(VersionConflict):
        repo.write_title("doc", NOTES, "Autre", version)


def test_a_property_is_set_then_removed(repo):
    version = repo.read_source("doc", NOTES).version

    version = repo.write_property("doc", NOTES, "statut", "fait", version).version
    assert [(p.name, p.value) for p in repo.get_page("doc", NOTES).properties] == [("statut", "fait")]
    repo.write_property("doc", NOTES, "statut", None, version)
    assert repo.get_page("doc", NOTES).properties == ()


def test_a_typed_page_is_read_back_and_checks_its_version(repo):
    version = repo.get_page("doc", NOTES).version
    changed = MindMap((Root(Node("Écrire", note="Le texte."), 0, 0),))

    new_version = repo.write_typed("doc", NOTES, MINDMAP_TYPE, changed, version)

    assert repo.read_typed("doc", NOTES, MINDMAP_TYPE) == (changed, new_version)
    assert new_version != version
    with pytest.raises(VersionConflict):
        repo.write_typed("doc", NOTES, MINDMAP_TYPE, MindMap(()), version)


# --- Titres, liens, texte ---


def test_titles_start_with_the_main_page(repo):
    found = titles(repo.page_titles("doc"))

    assert found[0] == "Doc"
    assert sorted(found[1:]) == ["API", "Architecture", "Notes"]


def test_a_link_written_in_a_page_is_seen_from_its_target(repo):
    link = repo.link_markdown(NOTES, API, "l'API")
    repo.write_source("doc", NOTES, f"Voir {link}.", repo.read_source("doc", NOTES).version)

    assert titles(repo.linking_to("doc", API)) == ["Notes"]
    assert repo.links_of("doc")[NOTES] == (API,)
    assert repo.fix_links("doc", NOTES, f"Voir {link}.").broken == ()


def test_written_text_is_searchable(repo):
    repo.write_source("doc", NOTES, "Un mot rare : ornithorynque.", repo.read_source("doc", NOTES).version)

    texts = {t.page.id: t.text for t in repo.page_texts("doc")}
    assert "ornithorynque" in texts[NOTES]


# --- Déplacer ---


def test_a_moved_page_takes_its_children_and_keeps_its_links(repo):
    link = repo.link_markdown(NOTES, API, "l'API")
    repo.write_source("doc", NOTES, f"Voir {link}.", repo.read_source("doc", NOTES).version)

    moved = repo.move_page("doc", ARCHI, NOTES)

    assert moved == PageId.parse("doc/notes/architecture")
    assert not repo.page_exists("doc", ARCHI)
    assert repo.get_page("doc", moved.child("api")).title == "API"
    assert titles(repo.linking_to("doc", moved.child("api"))) == ["Notes"]


def test_a_page_cannot_be_moved_where_the_name_is_taken(repo):
    repo.create_page("doc", NOTES.child("architecture"), "Homonyme")

    with pytest.raises(AlreadyExists):
        repo.move_page("doc", ARCHI, NOTES)
    assert repo.page_exists("doc", API)


# --- Corbeille ---


def test_a_trashed_page_leaves_with_its_children_and_comes_back(repo):
    entry = repo.trash_page("doc", ARCHI)

    assert (entry.original, entry.title, entry.pages) == (ARCHI, "Architecture", 2)
    assert not repo.page_exists("doc", API)
    assert repo.list_trash("doc") == [entry]

    restored = repo.restore_page("doc", entry.id, NOTES)

    assert restored == NOTES.child("architecture")
    assert repo.get_page("doc", restored.child("api")).title == "API"
    assert repo.list_trash("doc") == []


def test_a_purged_entry_is_gone_for_good(repo):
    entry = repo.trash_page("doc", NOTES)

    repo.purge_trash("doc", entry.id)

    assert repo.list_trash("doc") == []
    with pytest.raises(TrashEntryNotFound):
        repo.restore_page("doc", entry.id, DOC)
    with pytest.raises(TrashEntryNotFound):
        repo.purge_trash("doc", entry.id)


def test_a_page_is_not_restored_over_one_with_the_same_name(repo):
    entry = repo.trash_page("doc", NOTES)
    repo.create_page("doc", NOTES, "Nouvelles notes")

    with pytest.raises(AlreadyExists):
        repo.restore_page("doc", entry.id, DOC)
    assert repo.list_trash("doc") == [entry]


# --- Pièces jointes ---


def test_an_attachment_is_kept_then_discarded(repo):
    path = repo.save_attachment("doc", NOTES, "plan.pdf", io.BytesIO(b"%PDF"), max_bytes=100)

    assert repo.attachment_exists("doc", path)
    assert content(repo.attachment_file("doc", path)) == b"%PDF"
    repo.discard_attachment("doc", path)
    assert not repo.attachment_exists("doc", path)
    with pytest.raises(AttachmentNotFound):
        repo.attachment_file("doc", path)


def test_a_too_large_attachment_is_refused_and_not_kept(repo):
    with pytest.raises(AttachmentTooLarge):
        repo.save_attachment("doc", NOTES, "gros.pdf", io.BytesIO(b"x" * 101), max_bytes=100)
    with pytest.raises(AttachmentNotFound):
        repo.attachment_file("doc", "doc/notes/gros.pdf")


def test_the_pages_that_have_a_sub_page_of_a_given_name_with_sub_pages_of_its_own(repo):
    assert repo.pages_with_folder("doc", "architecture") == [DOC]  # « architecture » a une sous-page : c'est un dossier
    assert repo.pages_with_folder("doc", "api") == []  # « api » n'a pas de sous-page
    assert repo.pages_with_folder("doc", "absent") == []


def test_a_fiche_of_a_crm_lives_in_a_folder_that_is_not_a_page(repo):
    clients, person = PageId.parse("doc/clients"), PageId.parse("doc/clients/personnes/jean")
    repo.create_page("doc", clients, "Clients", "", {"type": "crm"})
    assert not repo.page_exists("doc", person.parent)

    repo.create_page("doc", person, "Jean", "", {"type": "crm-personne"})

    assert repo.page_exists("doc", person.parent)
    assert titles(repo.list_children("doc", person.parent)) == ["Jean"]
    with pytest.raises(PageNotFound):
        repo.get_page("doc", person.parent)
    entry = repo.trash_page("doc", person)
    repo.restore_page("doc", entry.id, person.parent)
    assert repo.get_page("doc", person).title == "Jean"

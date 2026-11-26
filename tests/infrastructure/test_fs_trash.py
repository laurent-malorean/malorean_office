import os
import time
from pathlib import Path

import pytest

from wiki.application.ports import AlreadyExists, PageNotFound, TrashEntryNotFound
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ARCHI = PageId.parse("accueil/architecture")
API = PageId.parse("accueil/architecture/api")


def write(root: Path, relative: str, content: str = "") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write(tmp_path, "doc/wiki/accueil.md", "---\ntitle: Accueil\n---\n")
    write(tmp_path, "doc/wiki/accueil/architecture.md", "---\ntitle: Architecture\n---\n")
    write(tmp_path, "doc/wiki/accueil/architecture/api.md", "---\ntitle: API\n---\n")
    return tmp_path


@pytest.fixture
def repo(root: Path) -> FileSystemWorkspaceRepository:
    return FileSystemWorkspaceRepository(root)


def test_trashed_page_and_children_leave_the_workspace(root, repo):
    entry = repo.trash_page("doc", ARCHI)

    assert (entry.original, entry.title, entry.pages) == (ARCHI, "Architecture", 2)
    assert not repo.page_exists("doc", ARCHI)
    assert not repo.page_exists("doc", API)
    assert repo.list_children("doc", PageId.parse("accueil")) == []
    assert not (root / "doc/wiki/accueil").exists()  # dossier devenu vide


def test_trash_is_listed_most_recent_first(repo):
    first = repo.trash_page("doc", API)
    second = repo.trash_page("doc", ARCHI)

    assert [e.id for e in repo.list_trash("doc")] == [second.id, first.id]


def test_trash_is_specific_to_each_workspace(root, repo):
    write(root, "autre/wiki/index.md")
    repo.trash_page("doc", ARCHI)

    assert repo.list_trash("autre") == []


def test_trash_does_not_appear_as_a_workspace_or_a_page(repo):
    repo.trash_page("doc", ARCHI)

    assert [w.name for w in repo.list_workspaces()] == ["doc"]


def test_restore_in_place(root, repo):
    entry = repo.trash_page("doc", ARCHI)

    assert repo.restore_page("doc", entry.id, PageId.parse("accueil")) == ARCHI
    assert repo.get_page("doc", API).title == "API"
    assert repo.list_trash("doc") == []


def test_restore_under_another_page(repo):
    entry = repo.trash_page("doc", API)

    assert repo.restore_page("doc", entry.id, PageId.parse("accueil")) == PageId.parse("accueil/api")
    assert repo.page_exists("doc", PageId.parse("accueil/api"))


def test_restore_where_the_name_is_taken_is_refused_and_keeps_the_entry(root, repo):
    entry = repo.trash_page("doc", ARCHI)
    write(root, "doc/wiki/accueil/Architecture.md", "autre")

    with pytest.raises(AlreadyExists):
        repo.restore_page("doc", entry.id, PageId.parse("accueil"))
    assert [e.id for e in repo.list_trash("doc")] == [entry.id]


def test_unknown_entry(repo):
    with pytest.raises(TrashEntryNotFound):
        repo.restore_page("doc", "inconnue", PageId.parse("accueil"))
    with pytest.raises(TrashEntryNotFound):
        repo.restore_page("doc", "../../etc", PageId.parse("accueil"))


def test_trashing_an_unknown_page(repo):
    with pytest.raises(PageNotFound):
        repo.trash_page("doc", PageId.parse("accueil/absente"))


class _OtherRequestFirst:
    """Verrou d'écriture qui laisse passer une requête concurrente juste avant d'être pris."""

    def __init__(self, other) -> None:
        self._other = other

    def __enter__(self):
        other, self._other = self._other, lambda: None
        other()

    def __exit__(self, *exc):
        return False


def test_trashing_a_page_already_trashed_by_a_concurrent_request_leaves_no_ghost_entry(repo):
    lock = _OtherRequestFirst(lambda: FileSystemWorkspaceRepository(repo._root).trash_page("doc", API))
    repo._write_lock_of = lambda workspace: lock

    with pytest.raises(PageNotFound):
        repo.trash_page("doc", API)

    assert len(repo.list_trash("doc")) == 1


def test_restoring_an_entry_already_restored_by_a_concurrent_request_is_not_found(repo):
    entry = repo.trash_page("doc", API)
    other = FileSystemWorkspaceRepository(repo._root)
    lock = _OtherRequestFirst(lambda: other.restore_page("doc", entry.id, ARCHI))
    repo._write_lock_of = lambda workspace: lock

    with pytest.raises(TrashEntryNotFound):
        repo.restore_page("doc", entry.id, ARCHI)

    assert repo.page_exists("doc", API)


def test_page_restored_elsewhere_keeps_its_links_and_those_of_its_children_working(root, repo):
    write(root, "doc/wiki/accueil/glossaire.md", "Glossaire.")
    write(root, "doc/wiki/accueil/architecture/api.md", "[G](../glossaire.md) [V](api/v1.md) [E](https://x.org/a.md)\n")
    write(root, "doc/wiki/accueil/architecture/api/v1.md", "[G](../../glossaire.md) [A](../api.md)\n\n```\n[G](../glossaire.md)\n```\n")
    api_entry = repo.trash_page("doc", API)
    repo.trash_page("doc", ARCHI)

    restored = repo.restore_page("doc", api_entry.id, PageId.parse("accueil"))

    assert restored == PageId.parse("accueil/api")
    assert (root / "doc/wiki/accueil/api.md").read_text(encoding="utf-8") == (
        "[G](glossaire.md) [V](api/v1.md) [E](https://x.org/a.md)\n"
    )
    assert (root / "doc/wiki/accueil/api/v1.md").read_text(encoding="utf-8") == (
        "[G](../glossaire.md) [A](../api.md)\n\n```\n[G](../glossaire.md)\n```\n"
    )
    page = repo.get_page("doc", restored)
    assert {span.link.target for span in page.blocks[0].spans if hasattr(span.link, "target")} == {
        PageId.parse("accueil/glossaire"),
        PageId.parse("accueil/api/v1"),
    }


def test_a_trashing_that_fails_halfway_puts_everything_back(root, repo, monkeypatch):
    from wiki.infrastructure.markdown_fs import trash as repository  # là où les pages vont à la corbeille

    replace = os.replace

    def children_cannot_move(source, destination):
        if Path(source).is_dir():
            raise PermissionError(source)
        replace(source, destination)

    monkeypatch.setattr(repository.os, "replace", children_cannot_move)

    with pytest.raises(PermissionError):
        repo.trash_page("doc", ARCHI)

    monkeypatch.setattr(repository.os, "replace", replace)
    assert repo.page_exists("doc", ARCHI) and repo.page_exists("doc", API)
    assert repo.list_trash("doc") == []
    assert not any((root / "doc/wiki/.corbeille").iterdir())


def test_restoring_while_a_concurrent_request_just_restored_the_entry_is_not_found(repo, monkeypatch):
    entry = repo.trash_page("doc", API)
    other = FileSystemWorkspaceRepository(repo._root)
    read_entry = repo._trash_entry

    def restored_by_the_other_request_first(entry_dir):
        monkeypatch.setattr(repo, "_trash_entry", read_entry)
        other.restore_page("doc", entry.id, ARCHI)
        return read_entry(entry_dir)

    monkeypatch.setattr(repo, "_trash_entry", restored_by_the_other_request_first)

    with pytest.raises(TrashEntryNotFound):
        repo.restore_page("doc", entry.id, ARCHI)


def test_trashing_while_a_concurrent_request_just_trashed_the_page_is_not_found(repo, monkeypatch):
    from wiki.infrastructure.markdown_fs import trash as repository  # là où les pages vont à la corbeille

    read_title = repository._read_title

    def trashed_by_the_other_request_first(path):
        monkeypatch.setattr(repository, "_read_title", read_title)
        FileSystemWorkspaceRepository(repo._root).trash_page("doc", API)
        return read_title(path)

    monkeypatch.setattr(repository, "_read_title", trashed_by_the_other_request_first)

    with pytest.raises(PageNotFound):
        repo.trash_page("doc", API)
    assert len(repo.list_trash("doc")) == 1


def test_restoring_elsewhere_skips_hidden_and_unreadable_files(root, repo):
    write(root, "doc/wiki/accueil/glossaire.md", "Glossaire.")
    write(root, "doc/wiki/accueil/architecture/api/.assets/notes.md", "[G](../../../glossaire.md)")
    (root / "doc/wiki/accueil/architecture/api/latin1.md").write_bytes("[G](../../glossaire.md) é".encode("latin-1"))
    write(root, "doc/wiki/accueil/architecture/api/v1.md", "[G](../../glossaire.md)")
    api_entry = repo.trash_page("doc", API)
    repo.trash_page("doc", ARCHI)

    repo.restore_page("doc", api_entry.id, PageId.parse("accueil"))

    assert (root / "doc/wiki/accueil/api/v1.md").read_text(encoding="utf-8") == "[G](../glossaire.md)"
    assert (root / "doc/wiki/accueil/api/.assets/notes.md").read_text(encoding="utf-8") == "[G](../../../glossaire.md)"
    assert (root / "doc/wiki/accueil/api/latin1.md").read_bytes() == "[G](../../glossaire.md) é".encode("latin-1")


def test_pages_sent_to_the_trash_are_forgotten_from_memory(root, repo):
    old = time.time() - 60
    for page in root.rglob("*.md"):
        os.utime(page, (old, old))
    repo.get_page("doc", ARCHI)
    repo.get_page("doc", API)
    repo.get_page("doc", PageId.parse("accueil"))

    repo.trash_page("doc", ARCHI)

    assert [page_id for _, page_id in repo._memory("doc").pages] == [PageId.parse("accueil")]


def test_restoring_under_a_parent_trashed_meanwhile_is_refused_and_the_entry_stays(root, repo):
    entry = repo.trash_page("doc", API)
    other = FileSystemWorkspaceRepository(repo._root)
    lock = _OtherRequestFirst(lambda: other.trash_page("doc", ARCHI))
    repo._write_lock_of = lambda workspace: lock

    with pytest.raises(PageNotFound):
        repo.restore_page("doc", entry.id, ARCHI)

    assert entry.id in [e.id for e in repo.list_trash("doc")]
    assert not (root / "doc/wiki/accueil/architecture").exists()


def test_a_bin_entry_id_that_is_a_plain_file_is_not_found(root, repo):
    write(root, "doc/wiki/.corbeille/parasite", "x")

    with pytest.raises(TrashEntryNotFound):
        repo.restore_page("doc", "parasite", ARCHI)


def test_a_restore_that_fails_halfway_leaves_the_entry_whole_in_the_bin(root, repo, monkeypatch):
    from wiki.infrastructure.markdown_fs import trash as repository  # là où les pages vont à la corbeille

    entry = repo.trash_page("doc", ARCHI)
    replace = os.replace

    def children_cannot_move(source, destination):
        if Path(source).is_dir():
            raise PermissionError(source)
        replace(source, destination)

    monkeypatch.setattr(repository.os, "replace", children_cannot_move)
    with pytest.raises(PermissionError):
        repo.restore_page("doc", entry.id, PageId.parse("accueil"))
    monkeypatch.setattr(repository.os, "replace", replace)

    assert not repo.page_exists("doc", ARCHI)
    assert [e.pages for e in repo.list_trash("doc")] == [2]
    assert repo.restore_page("doc", entry.id, PageId.parse("accueil")) == ARCHI
    assert repo.page_exists("doc", API)


def test_restoring_elsewhere_never_reads_nor_replaces_a_symlink_to_a_file_outside_the_wiki(root, repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("dehors") / "secret.md"
    outside.write_text("[G](../../glossaire.md) secret", encoding="utf-8")
    (root / "doc/wiki/accueil/architecture/api").mkdir()
    (root / "doc/wiki/accueil/architecture/api/lien.md").symlink_to(outside)
    api_entry = repo.trash_page("doc", API)
    repo.trash_page("doc", ARCHI)

    repo.restore_page("doc", api_entry.id, PageId.parse("accueil"))

    restored_link = root / "doc/wiki/accueil/api/lien.md"
    assert restored_link.is_symlink()
    assert outside.read_text(encoding="utf-8") == "[G](../../glossaire.md) secret"


def test_a_stray_file_in_a_bin_entry_does_not_break_its_restoration(root, repo):
    write(root, "doc/wiki/accueil/glossaire.md", "Glossaire.")
    write(root, "doc/wiki/accueil/architecture/api.md", "[G](../glossaire.md)")
    api_entry = repo.trash_page("doc", API)
    repo.trash_page("doc", ARCHI)
    write(root, f"doc/wiki/.corbeille/{api_entry.id}/.DS_Store", "finder")

    repo.restore_page("doc", api_entry.id, PageId.parse("accueil"))

    assert (root / "doc/wiki/accueil/api.md").read_text(encoding="utf-8") == "[G](glossaire.md)"
    assert not (root / f"doc/wiki/.corbeille/{api_entry.id}").exists()


# --- Suppression définitive ---


def test_a_trash_entry_is_deleted_for_good_with_its_children_and_attachments(root, repo):
    write(root, "doc/wiki/accueil/architecture/schema.png", "image")
    entry = repo.trash_page("doc", ARCHI)

    repo.purge_trash("doc", entry.id)

    assert repo.list_trash("doc") == []
    assert not (root / "doc" / ".corbeille" / entry.id).exists()
    with pytest.raises(TrashEntryNotFound):
        repo.restore_page("doc", entry.id, PageId.parse("accueil"))


def test_deleting_for_good_removes_the_links_to_the_page_and_its_children_from_the_other_pages(root, repo):
    write(root, "doc/wiki/accueil.md", "---\ntitle: Accueil\n---\n[Architecture](accueil/architecture.md)\n\n[Glossaire](accueil/glossaire.md)\n")
    write(root, "doc/wiki/accueil/glossaire.md", "---\ntitle: Glossaire\n---\nVoir [l'API](architecture/api.md).\n")
    entry = repo.trash_page("doc", ARCHI)
    assert "[Architecture]" in (root / "doc/wiki/accueil.md").read_text(encoding="utf-8")  # à la corbeille : le lien reste

    repo.purge_trash("doc", entry.id)

    assert (root / "doc/wiki/accueil.md").read_text(encoding="utf-8") == "---\ntitle: Accueil\n---\n[Glossaire](accueil/glossaire.md)\n"
    assert (root / "doc/wiki/accueil/glossaire.md").read_text(encoding="utf-8") == "---\ntitle: Glossaire\n---\nVoir l'API.\n"


def test_a_link_to_a_page_created_again_at_the_same_place_is_kept(root, repo):
    write(root, "doc/wiki/accueil.md", "---\ntitle: Accueil\n---\n[Architecture](accueil/architecture.md)\n")
    entry = repo.trash_page("doc", ARCHI)
    write(root, "doc/wiki/accueil/architecture.md", "---\ntitle: Architecture\n---\nNeuve.\n")

    repo.purge_trash("doc", entry.id)

    assert "[Architecture](accueil/architecture.md)" in (root / "doc/wiki/accueil.md").read_text(encoding="utf-8")


def test_deleting_one_entry_keeps_the_others(root, repo):
    write(root, "doc/wiki/accueil/glossaire.md", "---\ntitle: Glossaire\n---\n")
    first = repo.trash_page("doc", ARCHI)
    second = repo.trash_page("doc", PageId.parse("accueil/glossaire"))

    repo.purge_trash("doc", first.id)

    assert [e.id for e in repo.list_trash("doc")] == [second.id]


@pytest.mark.parametrize("entry_id", ["inconnue", "", "..", ".", "../doc", "a/b"])
def test_deleting_an_unknown_or_invalid_entry_is_refused(root, repo, entry_id):
    repo.trash_page("doc", ARCHI)

    with pytest.raises(TrashEntryNotFound):
        repo.purge_trash("doc", entry_id)
    assert len(repo.list_trash("doc")) == 1
    assert (root / "doc" / "wiki" / "accueil.md").exists()

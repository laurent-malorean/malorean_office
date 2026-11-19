"""Déplacer une page sous une autre : elle part avec ses sous-pages et ses pièces jointes, et tous les liens
du workspace qui la concernent restent valides."""

from pathlib import Path

import pytest

from wiki.application.ports import AlreadyExists, PageNotFound
from wiki.domain.model import CannotMovePage, FileLink, PageId, PageLink
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository


def page(root: Path, path: str, body: str = "") -> None:
    file = root / "doc" / "wiki" / f"{path}.md"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(f"---\ntitle: {path.rsplit('/', 1)[-1]}\n---\n{body}", encoding="utf-8")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    page(tmp_path, "accueil", "[a](accueil/a.md) [b](accueil/b.md) [sous-b](accueil/b/sous-b.md) [pdf](accueil/b/doc.pdf)\n")
    page(tmp_path, "accueil/a", "Voir [b](b.md).\n")
    page(tmp_path, "accueil/b", "Voir [a](a.md), [ma sous-page](b/sous-b.md) et [mon pdf](b/doc.pdf).\n")
    page(tmp_path, "accueil/b/sous-b", "Retour à [b](../b.md).\n")
    (tmp_path / "doc/wiki/accueil/b/doc.pdf").write_bytes(b"%PDF")
    return tmp_path


@pytest.fixture
def repo(root) -> FileSystemWorkspaceRepository:
    return FileSystemWorkspaceRepository(root)


def links(repo, path: str) -> set:
    found = set()
    for block in repo.get_page("doc", PageId.parse(path)).blocks:
        for span in getattr(block, "spans", ()):
            if isinstance(span.link, PageLink):
                found.add(str(span.link.target))
            elif isinstance(span.link, FileLink):
                found.add(span.link.path)
    return found


def test_the_page_moves_with_its_subpages_and_attachments(root, repo):
    moved = repo.move_page("doc", PageId.parse("accueil/b"), PageId.parse("accueil/a"))

    assert moved == PageId.parse("accueil/a/b")
    assert (root / "doc/wiki/accueil/a/b.md").is_file()
    assert (root / "doc/wiki/accueil/a/b/sous-b.md").is_file()
    assert (root / "doc/wiki/accueil/a/b/doc.pdf").read_bytes() == b"%PDF"
    assert not (root / "doc/wiki/accueil/b.md").exists() and not (root / "doc/wiki/accueil/b").exists()


def test_every_link_of_the_workspace_still_leads_to_the_same_places(repo):
    repo.move_page("doc", PageId.parse("accueil/b"), PageId.parse("accueil/a"))

    assert links(repo, "accueil") == {"accueil/a", "accueil/a/b", "accueil/a/b/sous-b", "accueil/a/b/doc.pdf"}
    assert links(repo, "accueil/a") == {"accueil/a/b"}
    assert links(repo, "accueil/a/b") == {"accueil/a", "accueil/a/b/sous-b", "accueil/a/b/doc.pdf"}
    assert links(repo, "accueil/a/b/sous-b") == {"accueil/a/b"}


@pytest.mark.parametrize(
    ("page_id", "parent", "error"),
    [
        ("accueil", "accueil/a", CannotMovePage),  # page principale
        ("accueil/b", "accueil/b", CannotMovePage),  # sous elle-même
        ("accueil/b", "accueil/b/sous-b", CannotMovePage),  # sous une de ses sous-pages
        ("accueil/b", "accueil/absente", PageNotFound),
        ("accueil/absente", "accueil/a", PageNotFound),
    ],
)
def test_impossible_moves_are_refused_and_change_nothing(root, repo, page_id, parent, error):
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))

    with pytest.raises(error):
        repo.move_page("doc", PageId.parse(page_id), PageId.parse(parent))

    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) == before


def test_a_taken_name_at_the_destination_is_refused(root, repo):
    page(root, "accueil/a/B")

    with pytest.raises(AlreadyExists):
        repo.move_page("doc", PageId.parse("accueil/b"), PageId.parse("accueil/a"))
    assert (root / "doc/wiki/accueil/b.md").is_file()


def test_only_the_pages_that_cite_the_moved_page_are_read_again(root, monkeypatch):
    """Relire tout le wiki pour corriger ses liens rendrait un déplacement très lent sur un gros wiki."""
    import os
    import time

    page(root, "accueil/sans-lien", "Rien à voir.\n")
    old = time.time() - 60
    for file in root.rglob("*.md"):
        os.utime(file, (old, old))
    repo = FileSystemWorkspaceRepository(root)
    repo.links_of("doc")
    reads = []
    read_text = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: reads.append(self.name) or read_text(self, *a, **k))

    repo.move_page("doc", PageId.parse("accueil/b"), PageId.parse("accueil/a"))

    assert "sans-lien.md" not in reads
    assert links(repo, "accueil") == {"accueil/a", "accueil/a/b", "accueil/a/b/sous-b", "accueil/a/b/doc.pdf"}


def journal(root):
    return list((root / "doc").glob(".operation-en-cours*"))


def test_a_move_stopped_after_moving_the_files_is_finished_at_the_next_start(root, repo, monkeypatch):
    def stop(*args):
        raise SystemExit("arrêt du wiki")

    monkeypatch.setattr(repo, "_rebase_links_to", stop)
    with pytest.raises(SystemExit):
        repo.move_page("doc", PageId.parse("accueil/b"), PageId.parse("accueil/a"))
    assert journal(root)

    restarted = FileSystemWorkspaceRepository(root)
    restarted.prepare("doc")

    assert links(restarted, "accueil") == {"accueil/a", "accueil/a/b", "accueil/a/b/sous-b", "accueil/a/b/doc.pdf"}
    assert links(restarted, "accueil/a") == {"accueil/a/b"}
    assert links(restarted, "accueil/a/b") == {"accueil/a", "accueil/a/b/sous-b", "accueil/a/b/doc.pdf"}
    assert links(restarted, "accueil/a/b/sous-b") == {"accueil/a/b"}
    assert not journal(root)


def test_a_move_stopped_between_the_page_and_its_folder_is_finished_at_the_next_start(root, repo, monkeypatch):
    import os

    from wiki.infrastructure.markdown_fs import moves

    real_replace, done = os.replace, []

    def replace_once(origin, destination):
        """Le journal, puis la page, sont mis en place ; le wiki s'arrête avant son dossier."""
        if len(done) == 2:
            raise SystemExit("arrêt du wiki")
        done.append(origin)
        real_replace(origin, destination)

    monkeypatch.setattr(moves.os, "replace", replace_once)
    with pytest.raises(SystemExit):
        repo.move_page("doc", PageId.parse("accueil/b"), PageId.parse("accueil/a"))
    monkeypatch.undo()
    assert (root / "doc/wiki/accueil/a/b.md").is_file() and (root / "doc/wiki/accueil/b").is_dir()

    restarted = FileSystemWorkspaceRepository(root)
    restarted.prepare("doc")

    assert (root / "doc/wiki/accueil/a/b/sous-b.md").is_file() and not (root / "doc/wiki/accueil/b").exists()
    assert links(restarted, "accueil/a/b") == {"accueil/a", "accueil/a/b/sous-b", "accueil/a/b/doc.pdf"}
    assert links(restarted, "accueil/a/b/sous-b") == {"accueil/a/b"}
    assert not journal(root)


def test_a_finished_move_leaves_no_journal(root, repo):
    repo.move_page("doc", PageId.parse("accueil/b"), PageId.parse("accueil/a"))

    assert not journal(root)

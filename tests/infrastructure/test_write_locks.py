"""Les workspaces sont indépendants (directive.md) : une écriture longue dans l'un, comme le déplacement d'une page
dont il faut récrire les liens, n'empêche pas d'écrire dans un autre ; dans le même workspace, elle fait attendre."""

import threading
from pathlib import Path

import pytest

from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

ACCUEIL = PageId.parse("accueil")
X = PageId.parse("accueil/x")
Y = PageId.parse("accueil/y")


def write(root: Path, relative: str, content: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def repo(tmp_path):
    for workspace in ("a", "b"):
        write(tmp_path, f"{workspace}/wiki/accueil.md", "---\ntitle: Accueil\n---\nIntro.\n")
        write(tmp_path, f"{workspace}/wiki/accueil/x.md", "---\ntitle: X\n---\nX.\n")
        write(tmp_path, f"{workspace}/wiki/accueil/y.md", "---\ntitle: Y\n---\nY.\n")
    return FileSystemWorkspaceRepository(tmp_path)


@pytest.fixture
def move_in_progress(repo):
    """Un déplacement dans le workspace a, arrêté pendant la réécriture des liens (il tient son verrou) ; rend la
    fonction qui le laisse finir."""
    inside, release = threading.Event(), threading.Event()
    rewrite = repo._rebase_links_to

    def slow(*args, **kwargs):
        inside.set()
        release.wait(timeout=10)
        return rewrite(*args, **kwargs)

    repo._rebase_links_to = slow
    mover = threading.Thread(target=lambda: repo.move_page("a", X, Y))
    mover.start()
    assert inside.wait(timeout=5)
    yield release.set
    release.set()
    mover.join(timeout=10)


def write_page(repo, workspace, done):
    version = repo.get_page(workspace, ACCUEIL).version
    repo.write_source(workspace, ACCUEIL, "---\ntitle: Accueil\n---\nChangé.\n", version)
    done.set()


def writes_within(repo, workspace, seconds):
    done = threading.Event()
    threading.Thread(target=write_page, args=(repo, workspace, done), daemon=True).start()
    return done.wait(timeout=seconds)


def test_a_write_in_another_workspace_does_not_wait_for_a_move(repo, move_in_progress):
    assert writes_within(repo, "b", 2)


def test_a_write_in_the_same_workspace_waits_for_the_move(repo, move_in_progress):
    assert not writes_within(repo, "a", 0.5)

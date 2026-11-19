"""Déplacer une page : son bloc quitte l'ancienne page parente et apparaît à la fin de la nouvelle."""

from pathlib import Path

import pytest

from wiki.application.reading import OpenPage
from wiki.application.writing import MovePage
from wiki.domain.model import CannotMovePage, PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository


def page(root: Path, path: str, body: str = "") -> None:
    file = root / "doc" / "wiki" / f"{path}.md"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(f"---\ntitle: {path.rsplit('/', 1)[-1].upper()}\n---\n{body}", encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> FileSystemWorkspaceRepository:
    page(tmp_path, "accueil", "Intro.\n\n[A](accueil/a.md)\n\n[B](accueil/b.md)\n\n[C](accueil/c.md)\n")
    page(tmp_path, "accueil/a")
    page(tmp_path, "accueil/b", "Contenu de B.\n")
    page(tmp_path, "accueil/c", "Début de C.\n")
    return FileSystemWorkspaceRepository(tmp_path)


def sources(repo, path):
    return OpenPage(repo)("doc", PageId.parse(path)).page.block_sources


def test_the_page_block_moves_from_the_old_parent_to_the_end_of_the_new_one(repo):
    moved = MovePage(repo)("doc", PageId.parse("accueil/b"), PageId.parse("accueil/c"))

    assert moved.id == PageId.parse("accueil/c/b") and moved.title == "B"
    assert sources(repo, "accueil") == ("Intro.", "[A](accueil/a.md)", "[C](accueil/c.md)")
    assert sources(repo, "accueil/c") == ("Début de C.", "[B](c/b.md)")
    assert sources(repo, "accueil/c/b") == ("Contenu de B.",)


def test_a_page_without_block_in_its_parent_is_still_given_one_at_its_destination(repo, tmp_path):
    page(tmp_path, "accueil/c/seule", "Seule.\n")

    MovePage(repo)("doc", PageId.parse("accueil/c/seule"), PageId.parse("accueil/a"))

    assert sources(repo, "accueil/a") == ("[SEULE](a/seule.md)",)


def test_moving_under_the_same_parent_changes_nothing(repo):
    before = sources(repo, "accueil")

    MovePage(repo)("doc", PageId.parse("accueil/b"), PageId.parse("accueil"))

    assert sources(repo, "accueil") == before


def test_an_impossible_move_leaves_the_page_block_in_place(repo):
    before = sources(repo, "accueil")

    with pytest.raises(CannotMovePage):
        MovePage(repo)("doc", PageId.parse("accueil"), PageId.parse("accueil/a"))

    assert sources(repo, "accueil") == before


def test_a_taken_name_at_the_destination_puts_the_block_back(repo, tmp_path):
    from wiki.application.ports import AlreadyExists

    page(tmp_path, "accueil/c/b")
    before = sources(repo, "accueil")

    with pytest.raises(AlreadyExists):
        MovePage(repo)("doc", PageId.parse("accueil/b"), PageId.parse("accueil/c"))

    assert sources(repo, "accueil") == before


def test_a_move_stopped_before_its_new_link_leaves_the_page_reachable_from_its_old_parent(repo):
    """Le wiki arrêté entre deux écritures : la page déplacée a toujours un lien qui mène à elle."""

    class StopsBeforeTheNewLink(type(repo)):
        def write_blocks(self, workspace, page_id, chunks, expected_version):
            if page_id == PageId.parse("accueil/c"):
                raise SystemExit("arrêt du wiki")
            return super().write_blocks(workspace, page_id, chunks, expected_version)

    repo.__class__ = StopsBeforeTheNewLink
    with pytest.raises(SystemExit):
        MovePage(repo)("doc", PageId.parse("accueil/b"), PageId.parse("accueil/c"))

    assert "[B](accueil/c/b.md)" in sources(repo, "accueil")

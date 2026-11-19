"""Historique d'un workspace dans git : une version par enregistrement, avec son auteur ; lecture d'une page
telle qu'elle était."""

from pathlib import Path

import pytest

from wiki.domain.model import PageId
from wiki.infrastructure.git_history import GitHistory

ACCUEIL = PageId.parse("accueil")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nv1\n", encoding="utf-8")
    return tmp_path


def edit(root: Path, text: str) -> None:
    (root / "doc/wiki/accueil.md").write_text(f"---\ntitle: Accueil\n---\n{text}\n", encoding="utf-8")


def test_each_record_is_a_version_with_its_author(root):
    history = GitHistory(root)
    history.record("doc", "laurent", "Accueil modifiée")
    edit(root, "v2")
    history.record("doc", "clé chatgpt", "Accueil modifiée")

    versions = history.versions("doc", ACCUEIL)

    assert [(v.author, v.message) for v in versions] == [("clé chatgpt", "Accueil modifiée"), ("laurent", "Accueil modifiée")]
    assert versions[0].date >= versions[1].date


def test_nothing_changed_means_no_new_version(root):
    history = GitHistory(root)
    history.record("doc", "laurent", "a")

    assert history.record("doc", "laurent", "b") is None
    assert len(history.versions("doc", ACCUEIL)) == 1


def test_a_page_is_read_as_it_was(root):
    history = GitHistory(root)
    history.record("doc", "laurent", "v1")
    edit(root, "v2")
    history.record("doc", "laurent", "v2")

    old = history.versions("doc", ACCUEIL)[-1]

    assert history.page_at("doc", ACCUEIL, old.id).endswith("v1\n")


def test_the_history_follows_a_page_into_the_trash_and_back(root):
    history = GitHistory(root)
    (root / "doc/wiki/accueil").mkdir()
    page = root / "doc/wiki/accueil/note.md"
    page.write_text("---\ntitle: Note\n---\nnote\n", encoding="utf-8")
    history.record("doc", "laurent", "créée")
    trash = root / "doc/wiki/.corbeille/1/accueil"
    trash.mkdir(parents=True)
    page.rename(trash / "note.md")
    history.record("doc", "laurent", "à la corbeille")
    (trash / "note.md").rename(page)
    history.record("doc", "laurent", "restaurée")

    assert [v.message for v in history.versions("doc", PageId.parse("accueil/note"))] == ["restaurée", "à la corbeille", "créée"]


def test_temporary_files_are_not_kept(root):
    history = GitHistory(root)
    (root / "doc/wiki/.accueil.md.tmp").write_text("en cours", encoding="utf-8")
    (root / "doc/wiki/.obsidian").mkdir()
    (root / "doc/wiki/.obsidian/app.json").write_text("{}", encoding="utf-8")

    history.record("doc", "laurent", "a")

    assert history.tracked("doc") == ["accueil.md"]


def test_a_workspace_inside_another_git_repository_gets_no_history_of_its_own(tmp_path):
    # Cas du dépôt du code, qui contient des workspaces d'exemple : pas de dépôt imbriqué.
    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "ws/doc/wiki").mkdir(parents=True)
    (tmp_path / "ws/doc/wiki/accueil.md").write_text("x", encoding="utf-8")

    history = GitHistory(tmp_path / "ws")

    assert history.record("doc", "laurent", "a") is None
    assert not (tmp_path / "ws/doc/.git").exists()
    assert history.versions("doc", ACCUEIL) == []


def test_a_workspace_ignored_by_the_code_repository_gets_its_own_history(tmp_path):
    # Les workspaces du dépôt du code sont ignorés par lui : chacun versionne ses pages dans son propre dépôt.
    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text("ws/*\n", encoding="utf-8")
    (tmp_path / "ws/doc/wiki").mkdir(parents=True)
    (tmp_path / "ws/doc/wiki/accueil.md").write_text("x", encoding="utf-8")

    history = GitHistory(tmp_path / "ws")

    assert history.record("doc", "laurent", "a") is not None
    assert (tmp_path / "ws/doc/wiki/.git").is_dir()


def test_an_existing_repository_of_the_workspace_is_used(root):
    # Cas du dépôt créé par la sauvegarde automatique (cron).
    import subprocess

    subprocess.run(["git", "init", "-q", str(root / "doc/wiki")], check=True)

    assert GitHistory(root).record("doc", "laurent", "a") is not None


@pytest.mark.parametrize("version_id", ["0123456789abcdef0123456789abcdef01234567", "--output=/tmp/piege", "HEAD", "../x"])
def test_only_real_versions_can_be_read(root, version_id):
    from wiki.application.ports import VersionNotFound

    history = GitHistory(root)
    history.record("doc", "laurent", "v1")

    with pytest.raises(VersionNotFound):
        history.page_at("doc", ACCUEIL, version_id)


def test_a_version_from_when_the_page_was_elsewhere_can_be_read(root):
    history = GitHistory(root)
    (root / "doc/wiki/accueil").mkdir()
    page = root / "doc/wiki/accueil/note.md"
    page.write_text("---\ntitle: Note\n---\navant\n", encoding="utf-8")
    history.record("doc", "laurent", "créée")
    trash = root / "doc/wiki/.corbeille/1/accueil"
    trash.mkdir(parents=True)
    page.rename(trash / "note.md")
    history.record("doc", "laurent", "à la corbeille")
    (trash / "note.md").rename(page)
    page.write_text("---\ntitle: Note\n---\naprès\n", encoding="utf-8")
    history.record("doc", "laurent", "restaurée et modifiée")

    versions = history.versions("doc", PageId.parse("accueil/note"))

    assert history.page_at("doc", PageId.parse("accueil/note"), versions[1].id).endswith("avant\n")


def test_only_the_changed_pages_given_are_looked_at(root):
    """Vérifier tous les fichiers du workspace à chaque version ralentit avec sa taille."""
    history = GitHistory(root)
    history.record("doc", "laurent", "début")
    edit(root, "v2")
    (root / "doc/wiki/accueil").mkdir()
    (root / "doc/wiki/accueil/rapport.pdf").write_bytes(b"%PDF")  # pièce jointe de la page
    (root / "doc/wiki/accueil/autre.md").write_text("pas signalée", encoding="utf-8")

    history.record("doc", "laurent", "Accueil modifiée", [ACCUEIL])

    assert history.tracked("doc") == ["accueil.md", "accueil/rapport.pdf"]
    assert history.page_at("doc", ACCUEIL, history.versions("doc", ACCUEIL)[0].id).endswith("v2\n")


def test_a_given_page_unchanged_means_no_new_version(root):
    history = GitHistory(root)
    history.record("doc", "laurent", "a")

    assert history.record("doc", "laurent", "b", [ACCUEIL]) is None


def test_a_deleted_attachment_of_a_given_page_leaves_the_history(root):
    history = GitHistory(root)
    (root / "doc/wiki/accueil").mkdir()
    (root / "doc/wiki/accueil/rapport.pdf").write_bytes(b"%PDF")
    history.record("doc", "laurent", "avec pièce jointe")
    (root / "doc/wiki/accueil/rapport.pdf").unlink()
    edit(root, "sans pièce jointe")

    history.record("doc", "laurent", "pièce jointe supprimée", [ACCUEIL])

    assert history.tracked("doc") == ["accueil.md"]


def test_a_given_page_followed_into_the_trash_then_deleted_for_good(root):
    history = GitHistory(root)
    (root / "doc/wiki/accueil").mkdir()
    page = root / "doc/wiki/accueil/note.md"
    page.write_text("---\ntitle: Note\n---\nnote\n", encoding="utf-8")
    note = PageId.parse("accueil/note")
    history.record("doc", "laurent", "créée", [note])
    trash = root / "doc/wiki/.corbeille/1/accueil"
    trash.mkdir(parents=True)
    page.rename(trash / "note.md")
    history.record("doc", "laurent", "à la corbeille", [note])
    assert [v.message for v in history.versions("doc", note)] == ["à la corbeille", "créée"]

    (trash / "note.md").unlink()

    assert history.record("doc", "laurent", "supprimée", [note]) is not None
    assert history.tracked("doc") == []  # l'accueil, jamais signalée, n'a pas été vérifiée


def test_the_subpages_of_a_given_page_stay_in_the_history(root):
    history = GitHistory(root)
    (root / "doc/wiki/accueil/enfant").mkdir(parents=True)
    (root / "doc/wiki/accueil/enfant.md").write_text("enfant", encoding="utf-8")
    (root / "doc/wiki/accueil/enfant/petit.md").write_text("petit", encoding="utf-8")
    (root / "doc/wiki/accueil/enfant/schema.png").write_bytes(b"png")
    history.record("doc", "laurent", "début")
    edit(root, "v2")

    history.record("doc", "laurent", "Accueil modifiée", [ACCUEIL])

    assert history.tracked("doc") == ["accueil.md", "accueil/enfant.md", "accueil/enfant/petit.md", "accueil/enfant/schema.png"]



def test_the_repository_is_in_the_wiki_folder_and_holds_only_the_wiki(root):
    (root / "doc/autre-outil").mkdir()
    (root / "doc/autre-outil/donnees.txt").write_text("x", encoding="utf-8")

    GitHistory(root).record("doc", "laurent", "a")

    assert (root / "doc/wiki/.git").is_dir()
    assert not (root / "doc/.git").exists()
    assert GitHistory(root).tracked("doc") == ["accueil.md"]

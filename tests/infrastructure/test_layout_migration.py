"""Au démarrage, un workspace à l'ancien rangement (pages à sa racine) est rangé dans son dossier wiki/, avec tout son
contenu : sous-pages, pièces jointes, corbeille, historique git."""

import subprocess
from pathlib import Path

from wiki.infrastructure.markdown_fs.layout import move_old_workspaces_into_wiki


def write(root: Path, relative: str, content: str = "x") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_an_old_workspace_is_moved_into_its_wiki_folder_with_everything(tmp_path):
    write(tmp_path, "doc/accueil.md")
    write(tmp_path, "doc/accueil/notes.md")
    write(tmp_path, "doc/accueil/notes/schema.png")
    write(tmp_path, "doc/.corbeille/1/vieille.md")
    subprocess.run(["git", "init", "-q", str(tmp_path / "doc")], check=True)

    assert move_old_workspaces_into_wiki(tmp_path) == ["doc"]

    assert [p.name for p in (tmp_path / "doc").iterdir()] == ["wiki"]
    for moved in ("accueil.md", "accueil/notes.md", "accueil/notes/schema.png", ".corbeille/1/vieille.md", ".git/HEAD"):
        assert (tmp_path / "doc/wiki" / moved).is_file()


def test_a_main_page_named_wiki_is_moved_too(tmp_path):
    write(tmp_path, "w/wiki.md")
    write(tmp_path, "w/wiki/enfant.md")

    move_old_workspaces_into_wiki(tmp_path)

    assert (tmp_path / "w/wiki/wiki.md").is_file() and (tmp_path / "w/wiki/wiki/enfant.md").is_file()


def test_migrated_workspaces_and_other_folders_are_left_alone(tmp_path):
    write(tmp_path, "neuf/wiki/accueil.md")
    write(tmp_path, "neuf/autre-outil/x.md")
    write(tmp_path, "vide/notes.txt")
    write(tmp_path, ".cache/x.md")

    assert move_old_workspaces_into_wiki(tmp_path) == []
    assert (tmp_path / "neuf/autre-outil/x.md").is_file() and (tmp_path / "vide/notes.txt").is_file()


def test_a_page_file_left_at_the_root_of_a_migrated_workspace_moves_nothing(tmp_path):
    """Un fichier .md posé à la racine (à la main, par Obsidian, par un autre outil) ne range pas le wiki dans lui-même."""
    write(tmp_path, "doc/wiki/accueil.md")
    write(tmp_path, "doc/wiki/accueil/notes.md")
    write(tmp_path, "doc/notes.md")

    assert move_old_workspaces_into_wiki(tmp_path) == []
    assert (tmp_path / "doc/wiki/accueil.md").is_file() and (tmp_path / "doc/wiki/accueil/notes.md").is_file()
    assert (tmp_path / "doc/notes.md").is_file()

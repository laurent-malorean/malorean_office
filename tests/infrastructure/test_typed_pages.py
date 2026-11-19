"""Les pages d'un type se lisent et s'écrivent par un seul chemin, d'après le format inscrit pour leur type : un
nouveau type n'ajoute rien au stockage, seulement son format."""

from pathlib import Path

import pytest

from wiki.application.ports import VersionConflict
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs import page_formats
from wiki.infrastructure.markdown_fs.page_formats import PageFormat
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

PAGE = PageId.parse("accueil/semaine")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch) -> FileSystemWorkspaceRepository:
    (tmp_path / "doc/wiki/accueil").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")
    (tmp_path / "doc/wiki/accueil/semaine.md").write_text("---\ntitle: Semaine\ntype: agenda\n---\nlundi\nmardi\n", encoding="utf-8")
    days = PageFormat(
        read=lambda text: tuple(line for line in text.split("---\n")[-1].split("\n") if line),
        write=lambda text, days: text[: text.rindex("---\n") + 4] + "".join(f"{day}\n" for day in days),
    )
    monkeypatch.setitem(page_formats.PAGE_FORMATS, "agenda", days)
    return FileSystemWorkspaceRepository(tmp_path)


def test_a_page_of_a_registered_type_is_read_and_written_in_its_format(repo, tmp_path):
    days, version = repo.read_typed("doc", PAGE, "agenda")
    assert days == ("lundi", "mardi")

    new_version = repo.write_typed("doc", PAGE, "agenda", ("jeudi",), version)

    assert (tmp_path / "doc/wiki/accueil/semaine.md").read_text(encoding="utf-8") == "---\ntitle: Semaine\ntype: agenda\n---\njeudi\n"
    assert repo.read_typed("doc", PAGE, "agenda") == (("jeudi",), new_version)
    with pytest.raises(VersionConflict):
        repo.write_typed("doc", PAGE, "agenda", (), version)


def test_a_markdown_is_read_in_the_format_of_a_type(repo):
    assert repo.typed_of("agenda", "vendredi\n") == ("vendredi",)

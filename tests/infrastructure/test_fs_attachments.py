import io
from pathlib import Path

import pytest

from wiki.application.ports import AttachmentNotFound, AttachmentTooLarge, PageNotFound
from wiki.domain.model import FileLink, PageId, Paragraph, Span
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

GLOSSAIRE = PageId.parse("accueil/glossaire")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "doc/wiki/accueil").mkdir(parents=True)
    (tmp_path / "doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")
    (tmp_path / "doc/wiki/accueil/glossaire.md").write_text("---\ntitle: Glossaire\n---\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def repo(root: Path) -> FileSystemWorkspaceRepository:
    return FileSystemWorkspaceRepository(root)


def test_a_file_is_stored_in_the_page_folder(root, repo):
    path = repo.save_attachment("doc", GLOSSAIRE, "rapport.pdf", io.BytesIO(b"%PDF"), max_bytes=100)

    assert path == "accueil/glossaire/rapport.pdf"
    assert (root / "doc/wiki/accueil/glossaire/rapport.pdf").read_bytes() == b"%PDF"
    assert repo.list_children("doc", GLOSSAIRE) == []  # ce n'est pas une page


def test_a_taken_name_gets_a_number_like_obsidian(repo):
    repo.save_attachment("doc", GLOSSAIRE, "rapport.pdf", io.BytesIO(b"1"), max_bytes=100)
    repo.save_attachment("doc", GLOSSAIRE, "Rapport.pdf", io.BytesIO(b"2"), max_bytes=100)
    third = repo.save_attachment("doc", GLOSSAIRE, "rapport.pdf", io.BytesIO(b"3"), max_bytes=100)

    assert third == "accueil/glossaire/rapport 2.pdf"


def test_a_file_too_large_is_refused_and_leaves_nothing(root, repo):
    with pytest.raises(AttachmentTooLarge):
        repo.save_attachment("doc", GLOSSAIRE, "gros.bin", io.BytesIO(b"x" * 101), max_bytes=100)

    assert not (root / "doc/wiki/accueil/glossaire").exists() or not any((root / "doc/wiki/accueil/glossaire").iterdir())


def test_a_file_for_a_missing_page_is_refused(repo):
    with pytest.raises(PageNotFound):
        repo.save_attachment("doc", PageId.parse("accueil/absente"), "a.pdf", io.BytesIO(b"x"), max_bytes=100)


def test_reading_back_a_file(repo):
    path = repo.save_attachment("doc", GLOSSAIRE, "a.pdf", io.BytesIO(b"x"), max_bytes=100)

    assert repo.attachment_file("doc", path).read_bytes() == b"x"
    assert repo.attachment_exists("doc", path)


@pytest.mark.parametrize("path", ["accueil/absent.pdf", "accueil/glossaire.md", "../secret", "accueil/.cache", ""])
def test_only_existing_attachments_can_be_read(repo, path):
    with pytest.raises(AttachmentNotFound):
        repo.attachment_file("doc", path)
    assert not repo.attachment_exists("doc", path)


def test_discarding_a_file(repo):
    path = repo.save_attachment("doc", GLOSSAIRE, "a.pdf", io.BytesIO(b"x"), max_bytes=100)

    repo.discard_attachment("doc", path)

    assert not repo.attachment_exists("doc", path)


def test_links_to_files_are_read_as_file_links(root, repo):
    (root / "doc/wiki/accueil/glossaire.md").write_text(
        "---\ntitle: Glossaire\n---\n[rapport 1.pdf](glossaire/rapport%201.pdf)\n", encoding="utf-8"
    )

    page = repo.get_page("doc", GLOSSAIRE)

    assert page.blocks == (Paragraph((Span("rapport 1.pdf", link=FileLink("accueil/glossaire/rapport 1.pdf")),)),)
    assert repo.attachment_markdown(GLOSSAIRE, "accueil/glossaire/rapport 1.pdf", "rapport 1.pdf") == (
        "[rapport 1.pdf](glossaire/rapport%201.pdf)"
    )


def test_an_image_is_written_as_an_image_and_read_as_a_file_link(root, repo):
    assert repo.attachment_markdown(GLOSSAIRE, "accueil/glossaire/photo 1.png", "photo 1.png") == (
        "![photo 1.png](glossaire/photo%201.png)"
    )
    (root / "doc/wiki/accueil/glossaire.md").write_text(
        "---\ntitle: Glossaire\n---\n![photo 1.png](glossaire/photo%201.png)\n", encoding="utf-8"
    )

    page = repo.get_page("doc", GLOSSAIRE)

    assert page.blocks == (Paragraph((Span("photo 1.png", link=FileLink("accueil/glossaire/photo 1.png")),)),)


def test_attachments_follow_their_page_to_the_trash_and_back(root, repo):
    path = repo.save_attachment("doc", GLOSSAIRE, "a.pdf", io.BytesIO(b"x"), max_bytes=100)

    entry = repo.trash_page("doc", GLOSSAIRE)
    assert not repo.attachment_exists("doc", path)

    repo.restore_page("doc", entry.id, PageId.parse("accueil"))
    assert repo.attachment_file("doc", path).read_bytes() == b"x"

import pytest

from wiki.domain.model import FileLink, InvalidAttachment, Paragraph, Span, attachment_name, file_links, is_image


def test_the_file_name_keeps_only_the_name():
    assert attachment_name("rapport annuel.pdf") == "rapport annuel.pdf"
    assert attachment_name("C:\\Users\\moi\\photo.JPG") == "photo.JPG"
    assert attachment_name("../../secret.txt") == "secret.txt"
    assert attachment_name("  sans\tcontrôle\n.png ") == "sans contrôle .png"


@pytest.mark.parametrize("name", ["", "   ", ".cache", "..", "page.md", "PAGE.MD", "dossier/"])
def test_names_that_cannot_be_attachments_are_refused(name):
    with pytest.raises(InvalidAttachment):
        attachment_name(name)


def test_file_links_are_collected():
    blocks = (Paragraph((Span("a.pdf", link=FileLink("accueil/a.pdf")), Span(" texte"))),)

    assert file_links(blocks) == {"accueil/a.pdf"}


@pytest.mark.parametrize("name", ["photo.png", "Photo.JPG", "a.jpeg", "anim.gif", "x.webp", "schéma.svg", "dossier/c.PNG"])
def test_images_are_recognised_by_their_extension(name):
    assert is_image(name)


@pytest.mark.parametrize("name", ["rapport.pdf", "tableau.xlsx", "png", "photo.png.zip", "sans extension"])
def test_other_files_are_not_images(name):
    assert not is_image(name)

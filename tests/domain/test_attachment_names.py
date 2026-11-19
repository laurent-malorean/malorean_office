import pytest

from wiki.domain.model import FileLink, InvalidAttachment, Paragraph, Span, attachment_name, file_links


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

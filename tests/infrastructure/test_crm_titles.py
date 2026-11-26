"""Le titre d'un CRM et de ses fiches : le premier titre « # » de leur texte, jamais une propriété « title » (format
commun, docs/format-crm.md § 3). Un dossier de fiches n'est pas une page : les fiches s'ouvrent sans lui."""

import pytest

from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

COMPANY = "---\ntype: crm-entreprise\nsecteur: Industrie\n---\n# Acme\n\nNotes libres.\n"
COMPANY_ID = PageId.parse("ws/clients/entreprises/acme")
FOLDER_ID = PageId.parse("ws/clients/entreprises")
CRM_ID = PageId.parse("ws/clients")


def write(root, relative, content):
    path = root / "ws" / "wiki" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


@pytest.fixture
def root(tmp_path):
    write(tmp_path, "ws.md", "---\ntitle: Ws\n---\n")
    write(tmp_path, "ws/clients.md", "---\ntype: crm\n---\n# Clients\n")
    write(tmp_path, "ws/clients/entreprises/acme.md", COMPANY)
    return tmp_path


@pytest.fixture
def repo(root):
    return FileSystemWorkspaceRepository(root)


def text_of(root, relative="ws/clients/entreprises/acme.md"):
    return (root / "ws" / "wiki" / relative).read_text(encoding="utf-8")


def test_the_title_of_a_fiche_is_its_first_heading_and_its_text_is_what_follows(repo):
    page = repo.get_page("ws", COMPANY_ID)

    assert page.title == "Acme"
    assert page.markdown.strip() == "Notes libres."
    assert [p.name for p in page.properties] == ["type", "secteur"]


def test_the_title_of_the_crm_is_its_first_heading(repo):
    assert repo.get_page("ws", CRM_ID).title == "Clients"


def test_a_property_title_written_by_an_older_version_is_still_read_and_the_text_kept_as_is(root, repo):
    write(root, "ws/clients/entreprises/globex.md", "---\ntitle: Globex\ntype: crm-entreprise\n---\n# Intro\n")

    page = repo.get_page("ws", FOLDER_ID.child("globex"))

    assert page.title == "Globex"
    assert page.markdown.strip() == "# Intro"


def test_a_fiche_without_heading_nor_property_takes_the_name_of_its_file(root, repo):
    write(root, "ws/clients/entreprises/initech.md", "---\ntype: crm-entreprise\n---\nSans titre.\n")

    assert repo.get_page("ws", FOLDER_ID.child("initech")).title == "initech"


def test_a_heading_inside_a_code_block_is_not_the_title(root, repo):
    write(root, "ws/clients/entreprises/code.md", "---\ntype: crm-entreprise\n---\n```\n# Pas un titre\n```\n# Vrai titre\n")

    assert repo.get_page("ws", FOLDER_ID.child("code")).title == "Vrai titre"


def test_a_page_of_another_type_keeps_its_title_in_its_property(root, repo):
    write(root, "ws/note.md", "---\ntitle: Note\n---\n# Un titre du texte\n")

    page = repo.get_page("ws", PageId.parse("ws/note"))

    assert page.title == "Note"
    assert page.markdown.strip() == "# Un titre du texte"


def test_the_fiches_of_a_folder_without_page_are_listed_with_their_titles(repo):
    assert [(c.id, c.title) for c in repo.list_children("ws", FOLDER_ID)] == [(COMPANY_ID, "Acme")]
    assert repo.page_exists("ws", FOLDER_ID)


def test_a_new_fiche_is_written_with_its_title_as_heading_and_no_property_title(root, repo):
    repo.create_page("ws", PageId.parse("ws/clients/personnes/jean-dupont"), "Jean Dupont", "Notes.", {"type": "crm-personne", "fonction": "Acheteur"})

    assert text_of(root, "ws/clients/personnes/jean-dupont.md") == "---\ntype: crm-personne\nfonction: Acheteur\n---\n# Jean Dupont\n\nNotes.\n"
    assert not (root / "ws" / "wiki" / "ws" / "clients" / "personnes.md").exists()


def test_a_fiche_without_notes_is_written_with_its_heading_alone(root, repo):
    repo.create_page("ws", PageId.parse("ws/clients/projets/refonte"), "Refonte", "", {"type": "crm-projet"})

    assert text_of(root, "ws/clients/projets/refonte.md") == "---\ntype: crm-projet\n---\n# Refonte\n"


def test_a_new_crm_is_written_with_its_title_as_heading(root, repo):
    repo.create_page("ws", PageId.parse("ws/prospects"), "Prospects", "", {"type": "crm"})

    assert text_of(root, "ws/prospects.md") == "---\ntype: crm\n---\n# Prospects\n"


def test_renaming_a_fiche_changes_its_heading_only(root, repo):
    version = repo.get_page("ws", COMPANY_ID).version

    repo.write_title("ws", COMPANY_ID, "Acme Industries", version)

    assert text_of(root) == COMPANY.replace("# Acme\n", "# Acme Industries\n")


def test_renaming_a_fiche_written_by_an_older_version_moves_its_title_to_a_heading(root, repo):
    write(root, "ws/clients/entreprises/globex.md", "---\ntitle: Globex\ntype: crm-entreprise\n---\nNotes.\n")
    globex = FOLDER_ID.child("globex")

    repo.write_title("ws", globex, "Globex SA", repo.get_page("ws", globex).version)

    assert text_of(root, "ws/clients/entreprises/globex.md") == "---\ntype: crm-entreprise\n---\n# Globex SA\n\nNotes.\n"


def test_saving_the_notes_of_a_fiche_keeps_its_header_and_its_heading(root, repo):
    repo.write_source("ws", COMPANY_ID, "Autres notes.", repo.get_page("ws", COMPANY_ID).version)

    assert text_of(root) == "---\ntype: crm-entreprise\nsecteur: Industrie\n---\n# Acme\n\nAutres notes.\n"


def test_emptying_the_notes_of_a_fiche_keeps_its_heading(root, repo):
    repo.write_source("ws", COMPANY_ID, "", repo.get_page("ws", COMPANY_ID).version)

    assert text_of(root) == "---\ntype: crm-entreprise\nsecteur: Industrie\n---\n# Acme\n"


def test_a_fiche_goes_to_the_trash_and_comes_back_under_a_folder_without_page(repo):
    entry = repo.trash_page("ws", COMPANY_ID)
    assert not repo.page_exists("ws", COMPANY_ID)

    repo.restore_page("ws", entry.id, FOLDER_ID)

    assert repo.get_page("ws", COMPANY_ID).title == "Acme"


def test_the_fiches_without_folder_page_are_found_by_the_title_index_and_the_text_search(repo):
    assert "Acme" in [p.title for p in repo.page_titles("ws")]
    assert any(t.page.title == "Acme" and "Notes libres" in t.text for t in repo.page_texts("ws"))


def test_an_older_crm_with_folder_pages_still_opens(root, repo):
    write(root, "ws/clients/personnes.md", "---\ntitle: Personnes\ntype: crm-dossier\n---\n")
    write(root, "ws/clients/personnes/jean.md", "---\ntitle: Jean\ntype: crm-personne\n---\nNotes.\n")
    jean = PageId.parse("ws/clients/personnes/jean")

    assert repo.get_page("ws", jean).title == "Jean"
    assert repo.get_page("ws", jean.parent).title == "Personnes"
    assert [c.title for c in repo.list_children("ws", jean.parent)] == ["Jean"]

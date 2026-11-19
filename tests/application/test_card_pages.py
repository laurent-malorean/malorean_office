"""Ce que les actions d'un CRM ont en commun : une page vérifiée d'après son type, et les pages
d'un dossier lues en laissant de côté celles qui ne sont pas du type voulu, illisibles ou supprimées entre-temps."""

from pathlib import Path

import pytest

from wiki.application.card_pages import card_entries, checked_page
from wiki.application.ports import PageNotFound
from wiki.domain.crm import NotAnAction, action_of, is_action
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

TABLEAU = PageId.parse("accueil/actions")


@pytest.fixture
def repo(tmp_path: Path):
    wiki = tmp_path / "doc/wiki"
    (wiki / "accueil/actions").mkdir(parents=True)
    (wiki / "accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")
    (wiki / "accueil/actions.md").write_text("---\ntitle: Actions\ntype: crm-dossier\n---\n", encoding="utf-8")
    card = "---\ntitle: {title}\ntype: crm-action\nstatut: TODO\ndate: '2026-11-05'\nrang: '{rank}'\n---\n{body}"
    (wiki / "accueil/actions/un.md").write_text(card.format(title="Un", rank=1, body=""), encoding="utf-8")
    (wiki / "accueil/actions/deux.md").write_text(card.format(title="Deux", rank=2, body=""), encoding="utf-8")
    (wiki / "accueil/actions/note.md").write_text("---\ntitle: Note\n---\nPas une action.\n", encoding="utf-8")
    broken = card.format(title="Cassée", rank=3, body="#### Checklist : \n- [ ] x\n")  # une checklist sans nom
    (wiki / "accueil/actions/cassee.md").write_text(broken, encoding="utf-8")
    return FileSystemWorkspaceRepository(tmp_path)


def test_a_page_is_checked_against_its_type(repo):
    assert checked_page(repo, "doc", TABLEAU.child("un"), is_action, NotAnAction, "une action").title == "Un"
    with pytest.raises(NotAnAction, match="« Note » n'est pas une action"):
        checked_page(repo, "doc", TABLEAU.child("note"), is_action, NotAnAction, "une action")


def test_the_entries_of_a_page_are_its_readable_pages_of_the_type(repo):
    entries = card_entries(repo, "doc", TABLEAU, is_action, action_of)

    assert [(page.id, content.title) for page, content in entries] == [(TABLEAU.child("deux"), "Deux"), (TABLEAU.child("un"), "Un")]


def test_a_page_deleted_while_reading_is_left_aside(repo):
    class Racing:
        def __getattr__(self, name):
            return getattr(repo, name)

        def get_page(self, workspace, page_id):
            if page_id == TABLEAU.child("un"):
                raise PageNotFound(str(page_id))
            return repo.get_page(workspace, page_id)

    assert [page.title for page, _ in card_entries(Racing(), "doc", TABLEAU, is_action, action_of)] == ["Deux"]


def test_a_missing_folder_has_no_entries(repo):
    assert card_entries(repo, "doc", PageId.parse("accueil/absent"), is_action, action_of) == []

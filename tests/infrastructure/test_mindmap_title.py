"""Le titre d'une carte mentale : la propriété « title: » de l'en-tête, sinon la ligne « # Titre » du corps (écrite par
Malorean Notes), sinon le nom du fichier. Partout où le wiki montre un titre, c'est le même."""

from pathlib import Path

from wiki.application.mindmaps import OpenMindMap
from wiki.domain.model import PageId
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

CARTE = PageId.parse("accueil/carte")
FROM_NOTES = "---\ntype: mindmapping\nracines: [{x: 0, y: 0}]\n---\n# Lancement du produit\n\n- Clients\n"


def write(root: Path, relative: str, content: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def repo_with(root: Path, card: str) -> FileSystemWorkspaceRepository:
    write(root, "doc/wiki/accueil.md", "---\ntitle: Accueil\n---\n")
    write(root, "doc/wiki/accueil/carte.md", card)
    return FileSystemWorkspaceRepository(root)


def test_a_mindmap_without_title_property_takes_the_title_line_of_its_body(tmp_path):
    repo = repo_with(tmp_path, FROM_NOTES)

    assert repo.get_page("doc", CARTE).title == "Lancement du produit"


def test_the_title_property_wins_over_the_title_line(tmp_path):
    repo = repo_with(tmp_path, FROM_NOTES.replace("type:", "title: Propriété\ntype:"))

    assert repo.get_page("doc", CARTE).title == "Propriété"


def test_a_mindmap_with_neither_is_titled_by_its_file_name(tmp_path):
    repo = repo_with(tmp_path, "---\ntype: mindmapping\n---\n- Clients\n")

    assert repo.get_page("doc", CARTE).title == "carte"


def test_only_a_level_one_heading_is_a_title(tmp_path):
    repo = repo_with(tmp_path, "---\ntype: mindmapping\n---\n## Pas un titre\n#Pas un titre non plus\n- Clients\n")

    assert repo.get_page("doc", CARTE).title == "carte"


def test_the_first_level_one_heading_is_the_title(tmp_path):
    repo = repo_with(tmp_path, "---\ntype: mindmapping\n---\n\n# Premier  \n# Second\n- Clients\n")

    assert repo.get_page("doc", CARTE).title == "Premier"


def test_a_page_without_type_keeps_its_title_rule(tmp_path):
    repo = repo_with(tmp_path, "---\n---\n# Un titre dans le texte\n")

    assert repo.get_page("doc", CARTE).title == "carte"


def test_the_title_line_is_the_title_in_the_page_lists(tmp_path):
    repo = repo_with(tmp_path, FROM_NOTES)

    assert [c.title for c in repo.list_children("doc", PageId.parse("accueil"))] == ["Lancement du produit"]
    assert {str(p.id): p.title for p in repo.page_titles("doc")}["accueil/carte"] == "Lancement du produit"


def test_the_title_line_is_the_title_in_the_search_texts(tmp_path):
    repo = repo_with(tmp_path, FROM_NOTES)

    texts = {str(t.page.id): t for t in repo.page_texts("doc")}

    assert texts["accueil/carte"].page.title == "Lancement du produit"
    assert texts["accueil/carte"].folded_title == "lancement du produit"


def test_the_title_line_is_the_title_when_the_mindmap_is_opened(tmp_path):
    repo = repo_with(tmp_path, FROM_NOTES)

    assert OpenMindMap(repo)("doc", CARTE).page.title == "Lancement du produit"


def test_the_title_line_is_the_title_in_the_trash(tmp_path):
    repo = repo_with(tmp_path, FROM_NOTES)

    repo.trash_page("doc", CARTE)

    assert [entry.title for entry in repo.list_trash("doc")] == ["Lancement du produit"]


def test_a_title_changed_in_the_file_is_seen_at_once(tmp_path):
    repo = repo_with(tmp_path, FROM_NOTES)
    repo.page_titles("doc")
    write(tmp_path, "doc/wiki/accueil/carte.md", FROM_NOTES.replace("Lancement du produit", "Autre nom"))

    assert {str(p.id): p.title for p in repo.page_titles("doc")}["accueil/carte"] == "Autre nom"
    assert repo.get_page("doc", CARTE).title == "Autre nom"

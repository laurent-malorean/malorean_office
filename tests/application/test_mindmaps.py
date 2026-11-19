"""Cartes mentales : un type de page du wiki. Créer une carte sous une page, l'ouvrir, l'enregistrer ; une carte n'a pas
de sous-pages."""

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.mindmaps import ChangeMindMap, CreateMindMap, OpenMindMap, SaveMindMap
from wiki.application.ports import VersionConflict
from wiki.application.ai_writing import ChangePropertyNow
from wiki.application.reading import OpenPage
from wiki.application.writing import CreateChildPage, MovePage
from wiki.domain.mindmap import MindMap, Node, NotAMindMap, Root, add_node
from wiki.domain.model import InvalidProperty, PageHasNoSubPages, PageId, Property

ACCUEIL = PageId.parse("accueil")
CARTE = PageId.parse("accueil/lancement-produit")


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.set_chunks("doc", "accueil", ("Intro.",))
    return repo


def version(repo, page=ACCUEIL):
    return OpenPage(repo)("doc", page).page.version


def create(repo):
    return CreateMindMap(repo)("doc", ACCUEIL, "Lancement produit", 1, version(repo))


def test_a_mindmap_is_created_under_a_page_with_its_link_there(repo):
    summary = create(repo)

    assert summary.id == CARTE
    page = OpenPage(repo)("doc", CARTE).page
    assert page.title == "Lancement produit"
    assert Property("type", "mindmapping") in page.properties
    assert OpenPage(repo)("doc", ACCUEIL).page.block_sources[1] == "[Lancement produit](accueil/lancement-produit)"


def test_a_new_mindmap_is_empty(repo):
    create(repo)

    opened = OpenMindMap(repo)("doc", CARTE)

    assert opened.page.title == "Lancement produit"
    assert opened.mindmap == MindMap(())


def test_a_mindmap_is_saved_then_opened_again(repo):
    create(repo)
    mindmap = MindMap((Root(Node("Objectifs", (Node("Clients"),)), 120, 80),))

    new_version = SaveMindMap(repo)("doc", CARTE, mindmap, OpenMindMap(repo)("doc", CARTE).version)

    opened = OpenMindMap(repo)("doc", CARTE)
    assert opened.mindmap == mindmap and opened.version == new_version


def test_a_mindmap_changed_meanwhile_is_not_overwritten(repo):
    create(repo)

    with pytest.raises(VersionConflict):
        SaveMindMap(repo)("doc", CARTE, MindMap(()), "perimee")


def test_an_ordinary_page_is_not_opened_or_saved_as_a_mindmap(repo):
    with pytest.raises(NotAMindMap):
        OpenMindMap(repo)("doc", ACCUEIL)
    with pytest.raises(NotAMindMap):
        SaveMindMap(repo)("doc", ACCUEIL, MindMap(()), version(repo))


def test_a_mindmap_has_no_sub_pages(repo):
    create(repo)
    repo.add_page("doc", "accueil/notes", "Notes")

    with pytest.raises(PageHasNoSubPages):
        CreateChildPage(repo)("doc", CARTE, "Sous-page", 0, version(repo, CARTE))
    with pytest.raises(PageHasNoSubPages):
        MovePage(repo)("doc", PageId.parse("accueil/notes"), CARTE)
    assert not repo.page_exists("doc", PageId.parse("accueil/lancement-produit/sous-page"))


# --- Pour une IA : une opération sur la version du moment de la carte ---


def test_an_operation_is_applied_to_the_current_mindmap(repo):
    create(repo)
    SaveMindMap(repo)("doc", CARTE, MindMap((Root(Node("Objectifs"), 0, 0),)), OpenMindMap(repo)("doc", CARTE).version)

    view, path = ChangeMindMap(repo)("doc", CARTE, lambda mindmap: add_node(mindmap, (0,), "Clients"))

    assert path == (0, 0)
    assert view.mindmap == MindMap((Root(Node("Objectifs", (Node("Clients"),)), 0, 0),))
    assert OpenMindMap(repo)("doc", CARTE).mindmap == view.mindmap


def test_the_place_of_the_roots_is_not_an_ordinary_property(repo):
    create(repo)

    with pytest.raises(InvalidProperty):
        ChangePropertyNow(repo)("doc", CARTE, "racines", "x")
    with pytest.raises(InvalidProperty):
        ChangePropertyNow(repo)("doc", CARTE, "racines", None)

"""Tenue à la taille cible (10 000 pages par workspace, 5 personnes à la fois) : chaque opération courante reste sous
sa durée maximale. Les durées sont mesurées sur la machine qui lance les tests.

Celles que le wiki dépasse encore sont marquées « échec attendu » (xfail strict) : quand une évolution les fait passer,
le test le signale, et la marque est à retirer."""

import pytest

from tests.charge.conftest import WORKSPACE, mesurer
from wiki.application.use_cases import EditBlocks, FindPages, GetBacklinks, GetBranch, OpenPage, SearchPages
from wiki.domain.editing import InsertBlock
from wiki.domain.model import PageId

UNE_REQUETE = 2.0  # secondes : au-delà, l'attente se remarque, et bloque les autres
INSTANTANE = 0.2
PAGE = PageId.parse("accueil/s3/p4/f1")  # existe dès 2 pages par sous-section
TROP_LENT = pytest.mark.xfail(strict=True, reason="toutes les pages relues à chaque appel (mémoire de 5 000 résumés)")


@TROP_LENT
def test_search_in_the_content(repo):
    found = mesurer("recherche dans le contenu", UNE_REQUETE, lambda: SearchPages(repo)(WORKSPACE, "lorem"))
    assert found


@TROP_LENT
def test_find_a_page_by_its_title(repo):
    found = mesurer("choix d'une page par son titre", UNE_REQUETE, lambda: FindPages(repo)(WORKSPACE, "page 3-4-1"))
    assert found


@TROP_LENT
def test_the_pages_that_link_here(repo):
    linking = mesurer("pages qui pointent ici", UNE_REQUETE, lambda: GetBacklinks(repo)(WORKSPACE, PageId.parse("accueil")))
    assert linking


def test_a_branch_of_the_sidebar(repo):
    branch = mesurer("branche de la barre latérale", INSTANTANE, lambda: GetBranch(repo)(WORKSPACE, PageId.parse("accueil")))
    assert len(branch.children) == 50


def test_open_a_page(repo):
    view = mesurer("ouvrir une page", INSTANTANE, lambda: OpenPage(repo)(WORKSPACE, PAGE))
    assert view.page.title == "Page 3-4-1"


def test_change_a_block(repo):
    def change():
        page = repo.get_page(WORKSPACE, PAGE)
        return EditBlocks(repo)(WORKSPACE, PAGE, page.version, InsertBlock(0, "Ajout."))

    mesurer("modifier un bloc", INSTANTANE, change)


@TROP_LENT
def test_move_a_page_with_its_sub_pages(repo):
    moves = iter([("accueil/s1/p1", "accueil/s2/p0"), ("accueil/s2/p0/p1", "accueil/s1")])  # aller puis retour

    def move():
        page, parent = next(moves)
        return repo.move_page(WORKSPACE, PageId.parse(page), PageId.parse(parent))

    mesurer("déplacer une page de 50 sous-pages", UNE_REQUETE, move)

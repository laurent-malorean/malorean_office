"""Cas d'usage : lire et trouver. Les workspaces, une page et son entourage (fil d'Ariane, sous-pages, liens absents),
l'arborescence et ses branches, la recherche, le choix d'une page par son titre, les pages qui pointent ici."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from wiki.application.ports import PageNotFound, WorkspaceRepository
from wiki.domain.crm import is_fiche_folder
from wiki.domain.model import (
    Page,
    PageId,
    PageSource,
    PageSummary,
    Workspace,
    file_links,
    order_by_links,
    order_children,
    page_links,
)
from wiki.domain.search import SearchMatch, match_text, normalize, query_words


@dataclass(frozen=True)
class PageView:
    page: Page
    breadcrumb: tuple[PageSummary, ...]
    children: tuple[PageSummary, ...]
    missing_pages: frozenset[PageId] = frozenset()
    # Liens vers des fichiers joints absents (chemins dans le workspace).
    missing_files: frozenset[str] = frozenset()
    # Pages enfants sans lien dans le contenu de la page (par exemple, fichiers ajoutés à la main).
    unlinked_children: tuple[PageSummary, ...] = ()


@dataclass(frozen=True)
class PageTree:
    page: PageSummary
    children: tuple[PageTree, ...]
    # Vrai si la page a des sous-pages, même quand elles ne sont pas lues (branche repliée).
    has_children: bool = False


class ListWorkspaces:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self) -> list[Workspace]:
        return self._repository.list_workspaces()


class GetWorkspace:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, name: str) -> Workspace:
        return self._repository.get_workspace(name)


class GetPageTree:
    """Arborescence complète d'un workspace, depuis sa page principale."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, open: Collection[PageId] | None = None) -> PageTree:
        """D'après le titre et les liens de chaque page : aucune page n'est ouverte en entier. Avec open, seules
        ces pages montrent leurs sous-pages : le reste du wiki n'est pas lu, quelle que soit sa taille."""
        if open is not None:
            return self._branches(workspace, set(open))
        titles = self._repository.page_titles(workspace)
        links = self._repository.links_of(workspace)
        children: dict[PageId, list[PageSummary]] = {}
        for page in titles[1:]:
            children.setdefault(page.id.parent, []).append(page)

        def subtree(page: PageSummary) -> PageTree:
            ordered = order_by_links(children.get(page.id, []), links.get(page.id, ()))
            return PageTree(page, tuple(subtree(child) for child in ordered), bool(ordered))

        return subtree(titles[0])

    def _branches(self, workspace: str, open: set[PageId]) -> PageTree:
        def branch(page: PageSummary) -> PageTree:
            if page.id not in open:
                return PageTree(page, (), self._repository.has_children(workspace, page.id))
            children = _children(self._repository, workspace, self._repository.get_page(workspace, page.id))
            return PageTree(page, tuple(branch(child) for child in children), bool(children))

        main_page = self._repository.get_workspace(workspace).main_page
        return branch(self._repository.get_page(workspace, main_page).summary)


@dataclass(frozen=True)
class Branch:
    """Une page de l'arborescence de la barre latérale ; has_branches : une de ses sous-pages a des sous-pages."""

    page: PageSummary
    has_branches: bool


@dataclass(frozen=True)
class BranchView:
    page: PageSummary
    children: tuple[Branch, ...]


class GetBranch:
    """Une branche de l'arborescence : les sous-pages de la page qui ont elles-mêmes des sous-pages, dans l'ordre de
    la page. Une branche à la fois : on déplie la page pour voir la suite, quelle que soit la taille du wiki."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> BranchView:
        page = self._repository.get_page(workspace, page_id)
        children = [c for c in _children(self._repository, workspace, page) if self._repository.has_children(workspace, c.id)]
        return BranchView(page.summary, tuple(Branch(c, self._repository.has_branches(workspace, c.id)) for c in children))


def _children(repository: WorkspaceRepository, workspace: str, page: Page) -> list[PageSummary]:
    """Les pages enfants, dans l'ordre de leurs liens dans la page."""
    return order_children(repository.list_children(workspace, page.id), page.blocks)


class OpenPage:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def _ancestor(self, workspace: str, page_id: PageId) -> PageSummary | None:
        """Un ancêtre du fil d'Ariane ; None pour un dossier de fiches, qui n'a pas de page."""
        try:
            return self._repository.get_page(workspace, page_id).summary
        except PageNotFound:
            if is_fiche_folder(page_id):
                return None
            raise

    def __call__(self, workspace: str, page_id: PageId) -> PageView:
        page = self._repository.get_page(workspace, page_id)
        ancestors = tuple(a for a in (self._ancestor(workspace, ancestor) for ancestor in page_id.lineage[:-1]) if a)
        children = tuple(_children(self._repository, workspace, page))
        linked = page_links(page.blocks)
        return PageView(
            page=page,
            breadcrumb=(*ancestors, page.summary),
            children=children,
            unlinked_children=tuple(child for child in children if child.id not in linked),
            # Un lien vers une page absente ne mène nulle part.
            missing_pages=frozenset(
                target for target in linked if not self._repository.page_exists(workspace, target)
            ),
            missing_files=frozenset(
                path for path in file_links(page.blocks) if not self._repository.attachment_exists(workspace, path)
            ),
        )


class SearchPages:
    """Recherche dans toutes les pages d'un workspace, meilleurs résultats d'abord."""

    LIMIT = 20

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, query: str) -> list[SearchMatch]:
        words = query_words(query)
        if not words:
            self._repository.get_workspace(workspace)
            return []
        matches = [match for page in self._repository.page_texts(workspace) if (match := match_text(page, words))]
        matches.sort(key=lambda m: (-m.score, m.page.title.casefold()))
        return matches[: self.LIMIT]


@dataclass(frozen=True)
class FoundPage:
    id: PageId
    title: str
    path: str  # titres des pages parentes, « Accueil › Architecture »


class FindPages:
    """Pages dont le titre (ou celui d'une page parente) contient tous les mots, sans majuscules ni accents :
    celles dont le titre les contient d'abord, puis dans l'ordre de leur chemin. Pour choisir une page."""

    LIMIT = 20

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, query: str, limit: int = LIMIT, in_path: bool = True) -> list[FoundPage]:
        words = query_words(query)
        titles = {page.id: page.title for page in self._repository.page_titles(workspace)}
        found = []
        for page_id, title in titles.items():
            path = " › ".join(titles[a] for a in page_id.lineage[:-1] if a in titles)
            in_title, path_words = normalize(title), normalize(path) if in_path else ""
            if all(word in in_title or word in path_words for word in words):
                in_title_only = all(word in in_title for word in words)
                found.append((not in_title_only, normalize(f"{path} › {title}"), FoundPage(page_id, title, path)))
        found.sort(key=lambda item: item[:2])
        return [page for *_, page in found[:limit]]


class GetPageSource:
    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> PageSource:
        return self._repository.read_source(workspace, page_id)


class GetBacklinks:
    """Les pages qui contiennent un lien vers cette page (elle-même exceptée)."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        self._repository.get_page(workspace, page_id)
        return self._repository.linking_to(workspace, page_id)

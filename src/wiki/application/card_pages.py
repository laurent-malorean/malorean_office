"""Ce que les cartes d'un Kanban et les actions d'un CRM ont en commun, chacune une page à elle : leur page naît sous un nom
libre (suivi d'un numéro s'il est pris), se vérifie d'après son type, se lit en laissant de côté celles rendues illisibles, et
leur rang se range colonne par colonne."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from wiki.application.ports import AlreadyExists, PageNotFound, WorkspaceRepository
from wiki.domain.card_body import InvalidCard
from wiki.domain.model import Page, PageId


def create_numbered_page(repository: WorkspaceRepository, workspace: str, parent: PageId, name: str, title: str, body: str,
                         properties: Mapping[str, str]) -> PageId:
    """Crée la page sous parent, nommée name, ou name-2, name-3… si le nom est pris ; rend son identifiant."""
    for number in range(1, 1000):
        page_id = parent.child(name if number == 1 else f"{name}-{number}")
        try:
            repository.create_page(workspace, page_id, title, body, dict(properties))
        except AlreadyExists:
            continue
        return page_id
    raise AlreadyExists(name)


def checked_page(repository: WorkspaceRepository, workspace: str, page_id: PageId, is_kind: Callable[[Page], bool],
                 error: type[Exception], what: str) -> Page:
    """La page, si elle est de ce type (is_kind) ; sinon error, « … n'est pas what »."""
    page = repository.get_page(workspace, page_id)
    if not is_kind(page):
        raise error(f"« {page.title} » n'est pas {what}")
    return page


def card_entries(repository: WorkspaceRepository, workspace: str, parent: PageId, is_kind: Callable[[Page], bool],
                 read: Callable[[Page], Any], invalid: tuple[type[Exception], ...] = ()) -> list[tuple[Page, Any]]:
    """Les pages sous parent qui sont de ce type, chacune avec son contenu lu (read), dans l'ordre des pages ; aucune si parent
    n'existe pas. Une page rendue illisible à la main (InvalidCard, ou une erreur de invalid), ou supprimée pendant la lecture,
    est laissée de côté."""
    if not repository.page_exists(workspace, parent):
        return []
    entries = []
    for child in repository.list_children(workspace, parent):
        try:
            page = repository.get_page(workspace, child.id)
            if is_kind(page):
                entries.append((page, read(page)))
        except (PageNotFound, InvalidCard, *invalid):
            continue
    return entries


def order_pages(repository: WorkspaceRepository, workspace: str, page_type: str, entries: Sequence[tuple[PageId, str, Any]],
                placed: Callable[[Any, int], Any]) -> dict[PageId, str]:
    """Range des cartes ou des actions dans cet ordre (rang 1, 2, 3…) : entries, chacune (sa page, sa version, son contenu) ;
    placed(contenu, rang) le contenu à sa place. Une page dont le contenu ne change pas n'est pas réécrite. Rend la nouvelle
    version de chaque page réécrite."""
    versions = {}
    for rank, (page_id, version, content) in enumerate(entries, start=1):
        if (moved := placed(content, rank)) != content:
            versions[page_id] = repository.write_typed(workspace, page_id, page_type, moved, version)
    return versions

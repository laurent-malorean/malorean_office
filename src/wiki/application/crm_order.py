"""L'ordre des actions dans une colonne du Kanban d'un CRM : choisi à la main, il se garde dans le rang de chaque action."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from wiki.application.card_pages import order_pages
from wiki.application.crm_common import crm_of
from wiki.application.ports import WorkspaceRepository
from wiki.domain.crm import ACTION_TYPE, NotAnAction, action_of, is_action
from wiki.domain.model import PageId


class OrderActions:
    """Classe les actions données dans cet ordre (rang 1, 2, 3…) : celles d'une colonne, dans la place choisie. Une action
    dont le rang ne change pas n'est pas réécrite. Tout est vérifié avant d'écrire : NotAnAction si l'une n'est pas une
    action de ce CRM, et aucune n'est alors classée."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, crm_id: PageId, action_ids: Sequence[PageId]) -> None:
        pages = [self._repository.get_page(workspace, action_id) for action_id in action_ids]
        for page in pages:
            if not is_action(page) or crm_of(page.id) != crm_id:
                raise NotAnAction(f"« {page.title} » n'est pas une action de ce CRM")
        entries = [(page.id, page.version, action_of(page)) for page in pages]
        order_pages(self._repository, workspace, ACTION_TYPE, entries, lambda action, rank: replace(action, rank=rank))

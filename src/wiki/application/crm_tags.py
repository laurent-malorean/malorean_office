"""Les tags du CRM, d'une entreprise, d'une personne et d'un projet : une liste dans leur page, écrite seulement s'il y en a au moins un."""

from __future__ import annotations

from collections.abc import Sequence

from wiki.application.ports import WorkspaceRepository
from wiki.domain.card_body import clean_tags
from wiki.domain.crm import TAGS_PROPERTY, is_company, is_crm, is_person, is_project
from wiki.domain.model import InvalidProperty, PageId


class ChangeTags:
    """Donne à une fiche (le CRM, une entreprise, une personne, un projet) les tags voulus : la liste complète, sans doublon (la casse ne
    compte pas) ; sans tag, la propriété disparaît. Un geste ne change que cette propriété ; sur la version donnée."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, tags: Sequence[str], version: str) -> str:
        page = self._repository.get_page(workspace, page_id)
        if not (is_crm(page) or is_company(page) or is_person(page) or is_project(page)):
            raise InvalidProperty(f"« {page.title} » n'est ni un CRM, ni une entreprise, ni une personne, ni un projet")
        wanted = clean_tags(tuple(tags), InvalidProperty)
        return self._repository.write_property(workspace, page_id, TAGS_PROPERTY, list(wanted) or None, version).version

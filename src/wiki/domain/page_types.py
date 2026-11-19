"""Le registre des types de page, et les règles communes à tous : une page d'un type n'a pas de sous-pages, et les
propriétés que son type gère ne se modifient pas à la main. Ajouter un type : le décrire (PageType) dans son module,
l'inscrire ici, et inscrire son format dans infrastructure/markdown_fs/page_formats.py."""

from __future__ import annotations

from wiki.domain import crm, kanban, mindmap
from wiki.domain.model import InvalidProperty, Page, PageHasNoSubPages, PageType, page_type

PAGE_TYPES: dict[str, PageType] = {t.name: t for t in (mindmap.PAGE_TYPE, kanban.PAGE_TYPE, kanban.CARD_PAGE_TYPE, crm.PAGE_TYPE, crm.FOLDER_PAGE_TYPE, crm.COMPANY_PAGE_TYPE, crm.PERSON_PAGE_TYPE,
                                                crm.ACTION_PAGE_TYPE, crm.PROJECT_PAGE_TYPE)}


def page_type_of(page: Page) -> PageType | None:
    """Le type de la page ; None pour une page ordinaire, ou d'un type inconnu."""
    return PAGE_TYPES.get(page_type(page))


def check_can_have_sub_pages(page: Page) -> None:
    """Une page d'un type (carte mentale, Kanban…) n'a pas de sous-pages : tout son contenu est dans son fichier."""
    kind = page_type(page)
    if kind:
        label = known.label if (known := PAGE_TYPES.get(kind)) else f"une page « {kind} »"
        raise PageHasNoSubPages(f"« {page.title} » est {label} : elle n'a pas de sous-pages")


def check_editable_property(page: Page, name: str) -> None:
    """Une propriété gérée par le type de la page (la place des racines d'une carte…) ne se modifie pas à la main."""
    if (kind := page_type_of(page)) is not None and name in kind.reserved:
        raise InvalidProperty(kind.reserved[name])

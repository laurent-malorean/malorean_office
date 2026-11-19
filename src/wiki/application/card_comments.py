"""Les commentaires d'une carte de Kanban ou d'une action du CRM écrites en Markdown (par l'éditeur de la page ou par une IA) :
signés et datés par le wiki, jamais au nom d'un autre (domain/card_body.py sign_page_comments). Les champs de la page (ses
propriétés) ne changent pas : seul son texte est écrit."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from wiki.application.ports import Clock
from wiki.domain.card_body import sign_page_comments
from wiki.domain.crm import ACTION_TYPE, action_from, action_of, is_action
from wiki.domain.kanban import CARD_TYPE, card_from, card_of, is_card
from wiki.domain.model import Page


def signed_card_page(page: Page, markdown: str, author: str, clock: Clock) -> tuple[str, Any] | None:
    """Pour une carte ou une action écrite en Markdown (son texte seul, sans l'en-tête) : (son type, ce qu'il faut enregistrer),
    ses nouveaux commentaires signés author et datés par le wiki ; ForeignComment si celui de quelqu'un d'autre change. None
    pour une autre page."""
    if is_action(page):
        kind, before, read = ACTION_TYPE, action_of(page), action_from
    elif is_card(page):
        kind, before, read = CARD_TYPE, card_of(page), card_from
    else:
        return None
    after = read({p.name: p.value for p in page.properties}, page.title, markdown)
    return kind, replace(after, comments=sign_page_comments(before.comments, after.comments, author, clock.now()))

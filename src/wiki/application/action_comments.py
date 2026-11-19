"""Les commentaires d'une action du CRM écrite en Markdown (par l'éditeur de la page ou par une IA) : signés et datés
par le wiki, jamais au nom d'un autre (domain/card_body.py sign_page_comments)."""

from __future__ import annotations

from dataclasses import replace

from wiki.application.ports import Clock
from wiki.domain.card_body import sign_page_comments
from wiki.domain.crm import Action, action_from, action_of, is_action
from wiki.domain.model import Page


def signed_action(page: Page, markdown: str, author: str, clock: Clock) -> Action | None:
    """Pour une action écrite en Markdown : l'action à enregistrer, ses nouveaux commentaires signés author et datés par
    le wiki ; ForeignComment si le commentaire de quelqu'un d'autre change. None pour une autre page."""
    if not is_action(page):
        return None
    before = action_of(page)
    after = action_from({p.name: p.value for p in page.properties}, page.title, markdown)  # le texte seul : sans l'en-tête
    return replace(after, comments=sign_page_comments(before.comments, after.comments, author, clock.now()))

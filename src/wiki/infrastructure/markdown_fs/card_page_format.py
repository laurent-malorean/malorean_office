"""La page d'une carte de Kanban ou d'une action du CRM : ses champs en propriétés de l'en-tête, son corps (card_body.py) en
texte. Écrire une carte ou une action ne remplace que ses lignes dans l'en-tête : les propriétés ajoutées à la main restent."""

from __future__ import annotations

from wiki.infrastructure.markdown_fs.front_matter import with_property, with_title, without_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_header


def rewritten_page(file: str, title: str, properties: dict[str, str], optional: tuple[str, ...], body: str) -> str:
    """La page avec ce titre et ces propriétés réécrits en place (celles de optional qu'elle n'a plus, retirées) ; son texte
    remplacé par body."""
    header, _ = split_header(file)
    header = with_title(header, title)
    for name, value in properties.items():
        header = with_property(header, name, value)
    for name in optional:
        if name not in properties:
            header = without_property(header, name)
    return header + (f"{body}\n" if body else "")

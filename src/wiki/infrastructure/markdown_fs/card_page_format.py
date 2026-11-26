"""La page d'une action du CRM : ses champs en propriétés de l'en-tête, son corps (card_body.py) en
texte. Écrire une carte ou une action ne remplace que ses lignes dans l'en-tête : les propriétés ajoutées à la main restent."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from wiki.infrastructure.markdown_fs.front_matter import with_property, with_yaml_property, without_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header
from wiki.infrastructure.markdown_fs.title_line import with_heading_title, with_text


def same_value(current: Any, wanted: str | list[str]) -> bool:
    """La propriété du fichier dit déjà ce qu'on veut écrire (écrite autrement, elle reste telle quelle : un geste ne change que
    le champ touché)."""
    if isinstance(wanted, list):
        if isinstance(current, str):  # une liste écrite comme un texte à virgules par une version plus ancienne
            current = [item.strip() for item in current.split(",") if item.strip()]
        return [str(item) for item in current or []] == wanted
    return ("" if current is None else str(current)) == wanted


def updated_header(header: str, properties: Mapping[str, str | list[str]], optional: tuple[str, ...] = ()) -> str:
    """L'en-tête avec ces propriétés : seules celles qui ont changé sont réécrites (une propriété vide n'est pas écrite) ; celles
    de optional qui ne sont plus dans properties sont retirées. Tout le reste de l'en-tête est gardé tel quel."""
    meta, _ = split_front_matter(header + "x") if header else ({}, "")
    for name, value in properties.items():
        if value in ("", []):  # une propriété vide n'est pas écrite
            header = without_property(header, name) if name in meta else header
        elif not (name in meta and same_value(meta[name], value)):
            header = with_yaml_property(header, name, value) if isinstance(value, list) else with_property(header, name, value)
    for name in optional:
        if name not in properties and name in meta:
            header = without_property(header, name)
    return header


def rewritten_page(file: str, title: str, properties: Mapping[str, str | list[str]], optional: tuple[str, ...], body: str | None) -> str:
    """La page avec ce titre (premier titre « # » du texte) et ces propriétés réécrits en place (voir updated_header) ; son texte
    sous le titre remplacé par body (None : gardé tel quel)."""
    header, text = split_header(file)
    page = with_heading_title(updated_header(header, properties, optional) + text, title)
    return page if body is None else with_text(page, body)

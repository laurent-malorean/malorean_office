"""En-tête YAML des pages (« front matter ») : le titre et les propriétés, comme dans Obsidian.

On ne réécrit jamais l'en-tête entier : seule la ligne de la propriété changée est remplacée,
ajoutée ou retirée, et tout le reste (commentaires, propriétés écrites dans Obsidian…) est conservé.
"""

from __future__ import annotations

import datetime
import re
from typing import Any

import yaml

from wiki.domain.model import TITLE_PROPERTY, Property


def read_properties(meta: dict[Any, Any]) -> tuple[Property, ...]:
    """Les propriétés de l'en-tête lu, dans leur ordre, sans le titre. Texte (ou vide) : modifiable."""
    properties = []
    for name, value in meta.items():
        if name == TITLE_PROPERTY:
            continue
        if isinstance(name, str) and (value is None or isinstance(value, str)):
            properties.append(Property(name, value or ""))
        else:
            properties.append(Property(str(name), _display(value), editable=False))
    return tuple(properties)


def _display(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, list):
        return ", ".join(_display(item) for item in value)
    return "" if value is None else str(value)


def with_title(header: str, title: str) -> str:
    """En-tête avec ce titre : la ligne « title » est remplacée sur place, ou ajoutée en tête."""
    return _with_line(header, TITLE_PROPERTY, _line(TITLE_PROPERTY, title), first=True)


def with_property(header: str, name: str, value: str) -> str:
    """En-tête avec cette propriété texte : sa ligne est remplacée sur place, ou ajoutée à la fin."""
    return _with_line(header, name, _line(name, value), first=False)


def with_yaml_property(header: str, name: str, value: Any) -> str:
    """En-tête avec cette propriété d'un autre genre (liste, objet…), écrite sur une ligne (« nom: [a, b] »)."""
    flow = yaml.safe_dump(value, default_flow_style=True, allow_unicode=True, width=10**9).strip()
    return _with_line(header, name, f"{_scalar(name)}: {flow}", first=False)


def without_property(header: str, name: str) -> str:
    return _with_line(header, name, None, first=False) if header else header


def _line(name: str, value: str) -> str:
    """« nom: valeur » en YAML ; une valeur vide s'écrit « nom: », comme dans Obsidian."""
    key = _scalar(name)
    return f"{key}: {_scalar(value)}" if value else f"{key}:"


def _scalar(text: str) -> str:
    """Un texte en YAML, entre guillemets seulement si nécessaire (« true », « a: b », « #x »…)."""
    return yaml.safe_dump([text], allow_unicode=True, width=10**9).strip().removeprefix("- ")


def _with_line(header: str, name: str, line: str | None, *, first: bool) -> str:
    if not header:
        return f"---\n{line}\n---\n" if line is not None else ""
    lines = header.rstrip("\n").split("\n")
    inner = lines[1:-1]
    key = re.compile(rf"^(?:{re.escape(name)}|{re.escape(_scalar(name))}|\"{re.escape(name)}\")\s*:")
    for i, existing in enumerate(inner):
        if key.match(existing):
            end = i + 1
            while end < len(inner) and inner[end][:1] in (" ", "\t", "-"):  # suite d'une valeur sur plusieurs lignes
                end += 1
            inner[i:end] = [line] if line is not None else []
            break
    else:
        if line is not None:
            inner.insert(0 if first else len(inner), line)
    return "\n".join([lines[0], *inner, lines[-1]]) + "\n"

"""Une carte mentale en Markdown, lisible telle quelle (et dans Obsidian) :

    ---
    title: Lancement
    type: mindmapping
    racines: [{x: 120, y: 80}, {x: 640, y: 300}]
    ---
    - Objectifs <!-- couleur: rouge -->  ← une puce de premier niveau : une racine (sa couleur en commentaire)
      > - Gagner 10 clients  ← la note du nœud : une citation juste sous lui (tout Markdown)
      - Clients **pro**   ← une sous-puce : un enfant
    - Risques

La place de chaque racine est dans l'en-tête, dans l'ordre des racines. Ce qui n'est ni une puce ni une note n'est pas
montré, mais n'est jamais perdu à l'enregistrement (mindmap_list.py) : le fichier est iso avec celui de Malorean Notes.
"""

from __future__ import annotations

import re

from wiki.domain.mindmap import ROOT_SPACING, ROOTS_PROPERTY, MindMap, Root
from wiki.infrastructure.markdown_fs.front_matter import with_title, with_yaml_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header
from wiki.infrastructure.markdown_fs.mindmap_list import merge_list, parse_list

_HEADING = re.compile(r"^#[ \t]+(.*\S)[ \t]*$")


def mindmap_heading(body: str) -> str:
    """Le titre écrit dans le corps d'une carte (« # Titre », comme le fait Malorean Notes) ; vide s'il n'y en a pas."""
    return next((match[1] for line in body.splitlines() if (match := _HEADING.match(line))), "")


def with_mindmap_heading(body: str, title: str) -> str:
    """Le corps avec cette ligne « # Titre » : celle du corps est remplacée sur place, sinon elle est ajoutée en tête,
    suivie d'une ligne vide. Le reste du corps ne change pas."""
    lines = body.split("\n")
    for number, line in enumerate(lines):
        if _HEADING.match(line.rstrip("\r")):
            lines[number] = f"# {title}" + ("\r" if line.endswith("\r") else "")
            return "\n".join(lines)
    return f"# {title}\n\n{body}"


def mindmap_retitled(file: str, title: str) -> str:
    """Le fichier d'une carte renommée : la ligne « # Titre » change, et « title: » seulement s'il existe déjà, pour qu'il
    ne la contredise pas. Une carte sans aucun des deux reçoit la ligne « # Titre ». Le reste ne change pas."""
    header, body = split_header(file)
    meta, _ = split_front_matter(file)
    if "title" in meta:
        header = with_title(header, title)
    if mindmap_heading(body) or "title" not in meta:
        body = with_mindmap_heading(body, title)
    return header + body


def read_mindmap(file: str) -> MindMap:
    meta, body = split_front_matter(file)
    trees = parse_list(body).nodes
    return MindMap(tuple(Root(tree, x, y) for tree, (x, y) in zip(trees, _places(meta, len(trees)), strict=True)))


def mindmap_file(file: str, mindmap: MindMap) -> str:
    """Le fichier de la carte, mis à jour : seuls la liste (ce qui y change) et la place des racines (si elle diffère de
    celle que le fichier donne déjà) sont réécrites ; tout le reste, lignes hors format comprises, est gardé tel quel."""
    header, body = split_header(file)
    meta, _ = split_front_matter(file)
    places = [(_plain(r.x), _plain(r.y)) for r in mindmap.roots]
    if places != [(_plain(x), _plain(y)) for x, y in _places(meta, len(places))]:
        header = with_yaml_property(header, ROOTS_PROPERTY, [{"x": x, "y": y} for x, y in places])
    return header + merge_list(parse_list(body), mindmap.roots)


def _places(meta: dict, count: int) -> list[tuple[float, float]]:
    """La place des count premiers nœuds racines d'après l'en-tête ; celle par défaut quand elle manque."""
    places = meta.get(ROOTS_PROPERTY)
    places = places if isinstance(places, list) else []
    result = []
    for index in range(count):
        place = places[index] if index < len(places) and isinstance(places[index], dict) else {}
        result.append((_number(place.get("x"), 0), _number(place.get("y"), index * ROOT_SPACING)))
    return result


def _number(value: object, default: float) -> float:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def _plain(value: float) -> float | int:
    return int(value) if float(value).is_integer() else round(value, 1)

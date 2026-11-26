"""Conversion d'un workspace à l'ancien format des CRM et des cartes mentales vers le nouveau (docs/format-crm.md ; procédure
de production : docs/migration.md). Une transformation de texte par fichier, qui ne touche que ce qui change : les propriétés et
le texte inconnus restent identiques octet pour octet. Les pages ordinaires ne sont jamais touchées, aucun fichier n'est
effacé ; un fichier qu'on ne sait pas lire est laissé tel quel et listé.

Ce qui change : le titre d'une fiche (propriété `title:`) passe en titre `#` ; l'action a `personnes` (la personne avec
l'entreprise de l'action) à la place de `personne` et `entreprise`, et perd son sens et son auteur ; `tags` et `etapes` en
listes ; `#### Checklist : nom` devient `#### Liste à cocher : nom` ; `- **auteur** · date · texte` devient `- date · texte` ;
une carte mentale reçoit son titre `#` (sa propriété `title` reste) et sa couleur `cyan` devient `turquoise`. Les pages de
dossier (`crm-dossier`) sont laissées en place : elles ne gênent rien."""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from wiki.domain.card_body import card_body, tags_from
from wiki.domain.crm import (
    ACTION_TYPE, COMPANY_TYPE, CRM_TYPE, PERSON_TYPE, PROJECT_TYPE, STEPS_PROPERTY, TAGS_PROPERTY, Action, person_entry,
)
from wiki.domain.mindmap import MINDMAP_TYPE
from wiki.domain.model import TITLE_PROPERTY, TYPE_PROPERTY
from wiki.infrastructure.markdown_fs.crm_format import action_file, read_action, read_steps
from wiki.infrastructure.markdown_fs.front_matter import with_yaml_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header
from wiki.infrastructure.markdown_fs.title_line import heading_line, with_text, without_legacy_title

_OLD_CHECKLIST = re.compile(r"^####[ \t]+Checklist[ \t]*:", re.MULTILINE | re.IGNORECASE)
_OLD_COMMENT = re.compile(r"^[-*+][ \t]+\*\*.+?\*\*[ \t]*·[ \t]*\d{4}-\d{2}-\d{2} \d{2}:\d{2}[ \t]*·", re.MULTILINE)
_OLD_COLOR = re.compile(r"(<!--\s*couleur\s*:\s*)cyan(\s*-->)")
_FICHE_TYPES = (CRM_TYPE, COMPANY_TYPE, PERSON_TYPE, PROJECT_TYPE)
_KINDS = {
    CRM_TYPE: "CRM", COMPANY_TYPE: "entreprise", PERSON_TYPE: "personne", PROJECT_TYPE: "projet", ACTION_TYPE: "action",
    MINDMAP_TYPE: "carte mentale",
}
_SKIPPED_FOLDERS = (".corbeille", ".index", ".git", ".obsidian")


@dataclass(frozen=True)
class Converted:
    """Un fichier converti : son chemin (depuis le dossier du wiki), sa sorte, ce qui change (en quelques mots) et son nouveau texte."""

    path: str
    kind: str
    changes: tuple[str, ...]
    before: str
    after: str


def convert_text(text: str) -> tuple[str, list[str]]:
    """(le nouveau texte, ce qui a changé) d'un fichier ; (le même texte, rien) s'il est déjà au nouveau format ou si ce n'est
    ni une fiche de CRM ni une carte mentale. ValueError (ou InvalidAction…) si une fiche n'est pas lisible."""
    meta, body = split_front_matter(text)
    kind = meta.get(TYPE_PROPERTY)
    if kind == ACTION_TYPE:
        return _action(text, meta, body)
    if kind in _FICHE_TYPES:
        return _fiche(text, meta, kind)
    if kind == MINDMAP_TYPE:
        return _mindmap(text, meta, body)
    return text, []


def kind_of(text: str) -> str:
    return _KINDS.get(split_front_matter(text)[0].get(TYPE_PROPERTY), "")


def _fiche(text: str, meta: dict, kind: str) -> tuple[str, list[str]]:
    changes, new = [], text
    if meta.get(TITLE_PROPERTY):
        new = without_legacy_title(new)
        changes.append("titre `title:` → titre `#`")
    if isinstance(meta.get(TAGS_PROPERTY), str):
        header, body = split_header(new)
        new = with_yaml_property(header, TAGS_PROPERTY, list(tags_from(meta[TAGS_PROPERTY]))) + body
        changes.append("tags en liste")
    if kind == CRM_TYPE and isinstance(meta.get(STEPS_PROPERTY), str):
        header, body = split_header(new)
        new = with_yaml_property(header, STEPS_PROPERTY, list(read_steps(text))) + body
        changes.append("étapes en liste")
    return new, changes


def _action(text: str, meta: dict, body: str) -> tuple[str, list[str]]:
    action = read_action(text)
    changes = []
    if meta.get(TITLE_PROPERTY):
        changes.append("titre `title:` → titre `#`")
    if "personne" in meta or "entreprise" in meta:
        changes.append("`personne` et `entreprise` → `personnes`")
    if isinstance(meta.get(TAGS_PROPERTY), str):
        changes.append("tags en liste")
    removed = [name for name in ("sens", "auteur") if name in meta]
    if removed:
        changes.append(f"propriétés retirées : {', '.join(removed)}")
    new = action_file(_persons_in_place(text, action), action)
    if isinstance(meta.get(TAGS_PROPERTY), str):  # écrits comme avant, un texte : un geste ne les réécrit pas, la conversion si
        header, rest = split_header(new)
        new = with_yaml_property(header, TAGS_PROPERTY, list(action.tags)) + rest
    if _OLD_CHECKLIST.search(body) or _OLD_COMMENT.search(body):
        new = with_text(new, card_body(action.description, action.checklists, action.comments))
        changes.append("listes à cocher et commentaires au nouveau format")
    if new == text:
        return text, []
    return new, changes or ["propriétés vides retirées"]


_OLD_PERSON_LINE = re.compile(r"^personne[ \t]*:.*(?:\n[ \t].*)*\n?", re.MULTILINE)


def _persons_in_place(text: str, action: Action) -> str:
    """Le fichier dont la ligne `personne` est remplacée, à la même place, par la ligne `personnes` (sans personne : retirée)."""
    header, body = split_header(text)
    flow = yaml.safe_dump([person_entry(p) for p in action.persons], default_flow_style=True, allow_unicode=True, width=10**9).strip()
    line = f"personnes: {flow}\n" if action.persons else ""
    return _OLD_PERSON_LINE.sub(lambda _: line, header, count=1) + body


def _mindmap(text: str, meta: dict, body: str) -> tuple[str, list[str]]:
    changes, new = [], text
    if meta.get(TITLE_PROPERTY) and heading_line(body) is None:
        header, rest = split_header(new)
        new = f"{header}# {meta[TITLE_PROPERTY]}\n{rest}"
        changes.append("titre `#` ajouté (la propriété `title:` reste)")
    if _OLD_COLOR.search(new):
        new = _OLD_COLOR.sub(r"\1turquoise\2", new)
        changes.append("couleur `cyan` → `turquoise`")
    return new, changes


@dataclass
class Plan:
    """Ce qu'une conversion changerait dans un workspace."""

    converted: list[Converted] = field(default_factory=list)
    unchanged: int = 0
    unreadable: list[tuple[str, str]] = field(default_factory=list)  # (chemin, pourquoi) : laissés tels quels

    def counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in self.converted:
            counts[item.kind] = counts.get(item.kind, 0) + 1
        return counts


def pages_of(wiki_directory: Path) -> Iterator[Path]:
    """Les fichiers Markdown du wiki d'un workspace, sans la corbeille, les index ni les dossiers cachés."""
    for folder, names, files in os.walk(wiki_directory):
        names[:] = sorted(n for n in names if n not in _SKIPPED_FOLDERS and not n.startswith("."))
        for name in sorted(files):
            if name.endswith(".md") and not name.startswith("."):
                yield Path(folder) / name


def plan_conversion(wiki_directory: Path) -> Plan:
    """Lit tous les fichiers du wiki et dit ce qu'on convertirait ; ne modifie rien."""
    plan = Plan()
    for path in pages_of(wiki_directory):
        relative = path.relative_to(wiki_directory).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
            new, changes = convert_text(text)
        except (UnicodeDecodeError, ValueError) as error:
            plan.unreadable.append((relative, f"{type(error).__name__} : {error}"))
            continue
        if changes:
            plan.converted.append(Converted(relative, kind_of(text), tuple(changes), text, new))
        else:
            plan.unchanged += 1
    return plan

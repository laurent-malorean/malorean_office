"""Le titre d'un CRM et de ses fiches : le premier titre « # » de leur texte (hors en-tête et hors bloc de code), jamais une
propriété « title » (format commun, docs/format-crm.md § 3). Le texte de la fiche est ce qui suit la ligne du titre.

Une fiche écrite par une version plus ancienne garde son titre en propriété « title » : elle est lue ainsi, et son titre passe
dans le texte à son prochain enregistrement."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from wiki.domain.crm import HEADING_TITLE_TYPES
from wiki.domain.mindmap import MINDMAP_TYPE
from wiki.domain.model import TITLE_PROPERTY, TYPE_PROPERTY
from wiki.infrastructure.markdown_fs.front_matter import without_property
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter, split_header

_PREFIX = "# "
_FENCES = ("```", "~~~")


@dataclass(frozen=True)
class HeadingLine:
    start: int  # où la ligne commence dans le texte
    length: int  # sa longueur, fin de ligne exclue
    text: str  # le titre, espaces ramenés à une seule
    after: int  # où commence le texte qui la suit


def _heading_text(line: str) -> str | None:
    if not line.startswith(_PREFIX):
        return None
    return " ".join(line[len(_PREFIX):].strip().rstrip("#").split()) or None


def heading_line(body: str) -> HeadingLine | None:
    """Le premier titre « # » du texte, hors bloc de code ; None s'il n'y en a pas."""
    in_code = False
    start = 0
    for piece in body.split("\n"):
        line = piece.rstrip("\r")
        if line.lstrip().startswith(_FENCES):
            in_code = not in_code
        elif not in_code and (text := _heading_text(line)) is not None:
            return HeadingLine(start, len(line), text, min(start + len(piece) + 1, len(body)))
        start += len(piece) + 1
    return None


def keeps_title_in_text(meta: dict[Any, Any]) -> bool:
    """Le titre de cette page est son premier titre « # » : c'est une fiche (ou un CRM) qui n'a pas de propriété « title »."""
    return meta.get(TYPE_PROPERTY) in HEADING_TITLE_TYPES and not meta.get(TITLE_PROPERTY)


def split_title(meta: dict[Any, Any], body: str, stem: str) -> tuple[str, str]:
    """(le titre, le texte) d'une page : la propriété « title » si elle l'a (le texte est alors tout le corps) ; pour une fiche
    ou un CRM, le premier titre « # » et ce qui le suit ; pour une carte mentale, son premier titre « # » (le texte reste entier) ;
    sinon le nom du fichier."""
    if given := meta.get(TITLE_PROPERTY):
        return str(given), body
    if meta.get(TYPE_PROPERTY) in HEADING_TITLE_TYPES and (found := heading_line(body)):
        return found.text, body[found.after:]
    if meta.get(TYPE_PROPERTY) == MINDMAP_TYPE and (found := heading_line(body)):
        return found.text, body  # une carte garde sa ligne « # Titre » dans son corps (fichier iso avec Malorean Notes)
    return stem, body


def title_of_file(text: str, stem: str) -> str:
    meta, body = split_front_matter(text)
    return split_title(meta, body, stem)[0]


def with_heading_title(file: str, title: str) -> str:
    """Le fichier avec ce titre en premier titre « # » : la ligne du titre est remplacée sur place, ou ajoutée en tête du texte.
    Une propriété « title » d'un ancien format est retirée, et son titre remplacé par celui-ci en tête du texte (un titre « # »
    du texte est alors du texte)."""
    legacy = bool(split_front_matter(file)[0].get(TITLE_PROPERTY))
    header, body = split_header(file)
    header = without_property(header, TITLE_PROPERTY)
    found = None if legacy else heading_line(body)
    if found and found.text == title:
        return header + body  # déjà ce titre : la ligne reste comme elle est écrite
    if found:
        return header + body[: found.start] + f"{_PREFIX}{title}" + body[found.start + found.length:]
    separator = "" if not body or body.startswith("\n") else "\n"
    return f"{header}{_PREFIX}{title}\n{separator}{body}"


def with_text(file: str, text: str) -> str:
    """Le fichier dont le texte sous le titre est remplacé : l'en-tête et la ligne du titre restent tels quels ; sans texte, le
    titre reste seul."""
    header, body = split_header(file)
    found = heading_line(body)
    head = body[: found.after] if found else ""
    if found and found.after == len(body) and not head.endswith("\n"):
        head += "\n"
    return header + head + (f"\n{text}\n" if text else "")


def new_page_text(header: str, title: str, text: str) -> str:
    """Le fichier d'une page neuve : l'en-tête, le titre « # », puis le texte après une ligne vide."""
    return f"{header}{_PREFIX}{title}\n" + (f"\n{text}\n" if text else "")


def without_legacy_title(file: str) -> str:
    """Le fichier d'une fiche écrite par une version plus ancienne (propriété « title ») avec son titre en premier titre « # » ;
    inchangé s'il n'a pas de propriété « title »."""
    given = split_front_matter(file)[0].get(TITLE_PROPERTY)
    return with_heading_title(file, str(given)) if given else file

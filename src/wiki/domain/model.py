"""Modèle métier : workspaces, pages, blocs. Aucune entrée/sortie."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from enum import StrEnum


class InvalidPageId(ValueError):
    pass


@dataclass(frozen=True)
class PageId:
    """Position d'une page dans le rangement : de la page principale à la page elle-même."""

    segments: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.segments:
            raise InvalidPageId("identifiant de page vide")
        for segment in self.segments:
            if not segment or segment.startswith(".") or "/" in segment or "\\" in segment:
                raise InvalidPageId(f"segment invalide : {segment!r}")

    @classmethod
    def parse(cls, raw: str) -> PageId:
        return cls(tuple(raw.split("/")))

    def __str__(self) -> str:
        return "/".join(self.segments)

    @property
    def parent(self) -> PageId | None:
        if len(self.segments) == 1:
            return None
        return PageId(self.segments[:-1])

    @property
    def lineage(self) -> tuple[PageId, ...]:
        return tuple(PageId(self.segments[: i + 1]) for i in range(len(self.segments)))

    def child(self, segment: str) -> PageId:
        return PageId((*self.segments, segment))


class Mark(StrEnum):
    BOLD = "bold"
    ITALIC = "italic"
    STRIKE = "strike"
    CODE = "code"


@dataclass(frozen=True)
class ExternalLink:
    url: str


@dataclass(frozen=True)
class PageLink:
    """Lien vers une page du même workspace."""

    target: PageId


@dataclass(frozen=True)
class FileLink:
    """Lien vers un fichier joint du même workspace ; path : chemin depuis la racine du workspace."""

    path: str


Link = ExternalLink | PageLink | FileLink


@dataclass(frozen=True)
class Span:
    """Morceau de texte portant ses mises en forme et, éventuellement, un lien."""

    text: str
    marks: frozenset[Mark] = field(default_factory=frozenset)
    link: Link | None = None


@dataclass(frozen=True)
class Paragraph:
    spans: tuple[Span, ...]


HEADING_LEVELS = range(1, 6)


@dataclass(frozen=True)
class Heading:
    level: int
    spans: tuple[Span, ...]

    def __post_init__(self) -> None:
        if self.level not in HEADING_LEVELS:
            raise ValueError(f"niveau de titre hors limites : {self.level}")


@dataclass(frozen=True)
class BulletItem:
    """Puce : peut contenir des puces ou des éléments de liste numérotée."""

    spans: tuple[Span, ...]
    children: tuple[ListItem, ...] = ()


@dataclass(frozen=True)
class NumberedItem:
    """Élément de liste numérotée : son numéro dépend de sa position parmi ses voisins."""

    spans: tuple[Span, ...]
    children: tuple[ListItem, ...] = ()


ListItem = BulletItem | NumberedItem


@dataclass(frozen=True)
class Todo:
    """Case à cocher : ne contient pas d'autres blocs."""

    checked: bool
    spans: tuple[Span, ...]


@dataclass(frozen=True)
class Quote:
    spans: tuple[Span, ...]


# Types de callout d'Obsidian ; chacun détermine une couleur et une icône.
CALLOUT_KINDS = (
    "note", "abstract", "info", "todo", "tip", "success", "question",
    "warning", "failure", "danger", "bug", "example", "quote",
)

_CALLOUT_ALIASES = {
    "summary": "abstract", "tldr": "abstract",
    "hint": "tip", "important": "tip",
    "check": "success", "done": "success",
    "help": "question", "faq": "question",
    "caution": "warning", "attention": "warning",
    "fail": "failure", "missing": "failure",
    "error": "danger",
    "cite": "quote",
}


def callout_kind(name: str) -> str:
    """Type de callout à partir du nom écrit ; un nom inconnu donne « note », comme dans Obsidian."""
    name = name.strip().lower()
    name = _CALLOUT_ALIASES.get(name, name)
    return name if name in CALLOUT_KINDS else "note"


def callout_title(name: str) -> str:
    """Titre par défaut, comme dans Obsidian : le type tel qu'écrit, avec une majuscule (« error » → « Error »)."""
    return name.strip().capitalize()


@dataclass(frozen=True)
class Callout:
    """Callout d'Obsidian : un type (couleur et icône), un titre, un contenu fait de blocs (y compris
    d'autres callouts) ; folded vaut None s'il n'est pas repliable, sinon s'il est replié au départ."""

    kind: str
    title: tuple[Span, ...]
    blocks: tuple[Block, ...] = ()
    folded: bool | None = None


@dataclass(frozen=True)
class CodeBlock:
    """Bloc de code, sans précision de langage."""

    text: str


@dataclass(frozen=True)
class Divider:
    pass


Cell = tuple[Span, ...]


@dataclass(frozen=True)
class Table:
    """Tableau de texte : une ligne d'en-tête, des lignes de cellules, et l'alignement de chaque colonne
    (« left », « center », « right » ou « » : non précisé). Une ligne plus courte que l'en-tête a des cellules vides."""

    header: tuple[Cell, ...]
    rows: tuple[tuple[Cell, ...], ...]
    aligns: tuple[str, ...]

    @property
    def cells(self) -> Iterator[Cell]:
        yield from self.header
        for row in self.rows:
            yield from row


@dataclass(frozen=True)
class ColumnMarker:
    """Repère de colonnes, propre au wiki : « start » ouvre les colonnes, « column » en commence une (avec son titre),
    « end » les ferme. Un bloc comme les autres : les blocs entre deux repères sont ceux de la colonne."""

    role: str  # "start" | "column" | "end"
    title: str = ""


@dataclass(frozen=True)
class LinkDefinitions:
    """Adresses de liens écrites à part (« [1]: https://… ») : gardées dans la page, jamais affichées."""

    text: str


# Union des types de blocs ; s'étend à chaque nouveau type.
Block = Paragraph | Heading | BulletItem | NumberedItem | Todo | Quote | Callout | CodeBlock | Divider | Table | ColumnMarker | LinkDefinitions


def block_spans(block: Block) -> Iterator[Span]:
    """Tout le texte d'un bloc, y compris celui des blocs qu'il contient."""
    match block:
        case Callout(title=title, blocks=blocks):
            yield from title
            for child in blocks:
                yield from block_spans(child)
        case BulletItem(spans=spans, children=children) | NumberedItem(spans=spans, children=children):
            yield from spans
            for child in children:
                yield from block_spans(child)
        case Paragraph(spans=spans) | Heading(spans=spans) | Todo(spans=spans) | Quote(spans=spans):
            yield from spans
        case Table() as table:
            for cell in table.cells:
                yield from cell


def page_links(blocks: Iterable[Block]) -> set[PageId]:
    return set(linked_pages(blocks))


def linked_pages(blocks: Iterable[Block]) -> list[PageId]:
    """Les pages liées, dans l'ordre de leur premier lien."""
    return list(
        dict.fromkeys(
            span.link.target for block in blocks for span in block_spans(block) if isinstance(span.link, PageLink)
        )
    )


def order_children(children: Iterable[PageSummary], parent_blocks: Iterable[Block]) -> list[PageSummary]:
    """Les pages enfants dans l'ordre de leurs liens dans la page parente ; celles sans lien
    viennent ensuite, par ordre alphabétique."""
    return order_by_links(children, linked_pages(parent_blocks))


def order_by_links(children: Iterable[PageSummary], links: Iterable[PageId]) -> list[PageSummary]:
    """Comme order_children, d'après les pages liées par la page parente, dans l'ordre."""
    rank = {page_id: n for n, page_id in enumerate(links)}
    return sorted(children, key=lambda child: (rank.get(child.id, len(rank)), child.title.casefold()))


class InvalidTitle(ValueError):
    pass


class InvalidProperty(ValueError):
    pass


class InvalidAttachment(ValueError):
    pass


def attachment_name(filename: str) -> str:
    """Nom sous lequel ranger un fichier joint : le nom seul (sans dossier), sur une ligne, pas caché,
    et pas « .md », qui en ferait une page."""
    name = re.split(r"[/\\]", filename)[-1]
    name = " ".join("".join(c if c.isprintable() else " " for c in name).split())
    if not name or name.startswith("."):
        raise InvalidAttachment("nom de fichier invalide")
    if name.lower().endswith(".md"):
        raise InvalidAttachment("un fichier .md est une page, pas une pièce jointe")
    return name


IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"})


def is_image(name: str) -> bool:
    """Une pièce jointe affichée dans la page, reconnue à son extension."""
    dot = name.rfind(".")
    return dot > 0 and name[dot:].lower() in IMAGE_EXTENSIONS


def file_links(blocks: Iterable[Block]) -> set[str]:
    return {
        span.link.path for block in blocks for span in block_spans(block) if isinstance(span.link, FileLink)
    }


@dataclass(frozen=True)
class Property:
    """Propriété d'une page, comme dans Obsidian (en-tête YAML du fichier). Seules les propriétés texte
    se modifient ; les autres (liste, date, nombre…) s'affichent telles quelles et sont conservées."""

    name: str
    value: str
    editable: bool = True


# Le titre est aussi dans l'en-tête, mais il se modifie comme titre, pas comme propriété.
TITLE_PROPERTY = "title"
# Le type d'une page : absent pour une page ordinaire, sinon « mindmapping », « crm »…
TYPE_PROPERTY = "type"
# Les couleurs des canevas Obsidian, dans leur ordre (1 à 6) : celles des étiquettes du Kanban d'un CRM.
CANVAS_COLORS = ("rouge", "orange", "jaune", "vert", "cyan", "violet")


class PageHasNoSubPages(ValueError):
    pass


@dataclass(frozen=True)
class PageType:
    """Un type de page (carte mentale, CRM…) : tout son contenu est dans son fichier, dans un format à lui. name : la
    valeur de sa propriété « type » ; label : ce qu'elle est, pour les messages (« une carte mentale ») ; reserved :
    les propriétés que le type gère lui-même, avec la raison pour laquelle elles ne se modifient pas à la main.
    Inscrit au registre (domain/page_types.py), avec son format (infrastructure/markdown_fs/page_formats.py)."""

    name: str
    label: str
    reserved: Mapping[str, str] = field(default_factory=dict)


def page_type(page: "Page") -> str:
    return next((p.value for p in page.properties if p.name == TYPE_PROPERTY), "")


def clean_property(name: str, value: str) -> tuple[str, str]:
    """Une propriété texte : un nom sur une ligne, non vide, autre que le titre ; une valeur sur une ligne."""
    if "\n" in name or "\r" in name:
        raise InvalidProperty("le nom tient sur une ligne")
    name = name.strip()
    if not name:
        raise InvalidProperty("le nom ne peut pas être vide")
    if name.lower() == TITLE_PROPERTY:
        raise InvalidProperty("le titre se modifie comme titre de la page")
    return name, " ".join(value.split())


def clean_title(title: str) -> str:
    """Un titre tient sur une ligne et n'est pas vide."""
    cleaned = " ".join(title.split())
    if not cleaned:
        raise InvalidTitle("le titre ne peut pas être vide")
    return cleaned


_LIGATURES = str.maketrans({"œ": "oe", "Œ": "oe", "æ": "ae", "Æ": "ae", "ß": "ss"})


def page_name(title: str) -> str:
    """Nom d'une page (ou d'un workspace) tiré de son titre : sert d'identifiant, donc doit être unique
    parmi ses voisins. Majuscules, accents et ponctuation sont ignorés."""
    ascii_text = unicodedata.normalize("NFKD", title.translate(_LIGATURES)).encode("ascii", "ignore").decode()
    name = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    if not name:
        raise InvalidTitle("le titre doit contenir au moins une lettre ou un chiffre")
    return name


@dataclass(frozen=True)
class PageSummary:
    id: PageId
    title: str


@dataclass(frozen=True)
class Page:
    id: PageId
    title: str
    blocks: tuple[Block, ...]
    # Empreinte de l'état enregistré : sert à refuser une modification faite sur un état périmé.
    version: str = ""
    # Markdown de chaque bloc, dans le même ordre que blocks.
    block_sources: tuple[str, ...] = ()
    # Markdown de la page (sans l'en-tête), tiré de la même lecture que le reste.
    markdown: str = ""
    # Propriétés de l'en-tête, dans leur ordre, sans le titre.
    properties: tuple[Property, ...] = ()

    @property
    def summary(self) -> PageSummary:
        return PageSummary(self.id, self.title)



@dataclass(frozen=True)
class PageText:
    """Ce que la recherche lit d'une page : son titre et son texte, sans mise en forme ; folded_title et folded_text :
    les mêmes en minuscules sans accents (domain/search.py normalize), préparés d'avance par un index."""

    page: PageSummary
    text: str
    folded_title: str | None = None
    folded_text: str | None = None


def page_text(blocks: Iterable[Block]) -> str:
    """Le texte d'une page, sans mise en forme, sur une ligne."""
    parts = []
    for block in blocks:
        if isinstance(block, CodeBlock):
            parts.append(block.text)
        elif isinstance(block, Table):
            parts.extend("".join(span.text for span in cell) for cell in block.cells)
        else:
            parts.append("".join(span.text for span in block_spans(block)))
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


@dataclass(frozen=True)
class PageSource:
    """Le Markdown d'une page (sa forme de référence) et la version dont il est issu."""

    markdown: str
    version: str


class CannotDeleteMainPage(ValueError):
    pass


class CannotMovePage(ValueError):
    """La page principale ne se déplace pas, ni une page sous elle-même ou sous une de ses sous-pages."""


def check_move(page_id: PageId, new_parent: PageId) -> None:
    if page_id.parent is None:
        raise CannotMovePage("la page principale ne se déplace pas")
    if new_parent.segments[: len(page_id.segments)] == page_id.segments:
        raise CannotMovePage("une page ne se range pas sous elle-même ni sous une de ses sous-pages")


def is_page_block(block: Block, page_id: PageId) -> bool:
    """Le bloc d'une page enfant : un paragraphe fait du seul lien vers elle."""
    return (
        isinstance(block, Paragraph)
        and len(block.spans) == 1
        and isinstance(block.spans[0].link, PageLink)
        and block.spans[0].link.target == page_id
    )


@dataclass(frozen=True)
class TrashEntry:
    """Une page supprimée, avec ses pages enfants, en attente d'une éventuelle restauration."""

    id: str
    original: PageId
    title: str
    deleted_at: str
    pages: int  # la page et toutes ses pages enfants


@dataclass(frozen=True)
class Workspace:
    name: str
    main_page: PageId

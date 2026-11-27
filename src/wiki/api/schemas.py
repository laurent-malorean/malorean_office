"""Contrats JSON de l'API et conversion depuis le domaine."""

from __future__ import annotations

from collections.abc import Callable

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from wiki.application.imports import TRANSCRIPT_PENDING
from wiki.application.reading import BranchView, PageTree, PageView
from wiki.domain.editing import BlockEdit, DeleteBlock, InsertBlock, MoveBlock, ReplaceBlock
from wiki.domain.search import SearchMatch, marked
from wiki.domain.crm import is_action, is_company, is_crm, is_person
from wiki.domain.board_columns import ColumnChange
from wiki.domain.card_body import Checklist, ChecklistItem, Comment
from wiki.domain.mindmap import is_mindmap
from wiki.domain.model import (
    Block,
    BulletItem,
    Callout,
    CodeBlock,
    ColumnMarker,
    Divider,
    Table,
    LinkDefinitions,
    ExternalLink,
    FileLink,
    Heading,
    Link,
    NumberedItem,
    PageId,
    PageLink,
    PageSource,
    PageSummary,
    Paragraph,
    Property,
    Quote,
    Span,
    Todo,
    TrashEntry,
    Workspace,
)


class WorkspaceOut(BaseModel):
    name: str
    main_page: str

    @classmethod
    def of(cls, workspace: Workspace) -> WorkspaceOut:
        return cls(name=workspace.name, main_page=str(workspace.main_page))


class PageSummaryOut(BaseModel):
    id: str
    title: str

    @classmethod
    def of(cls, summary: PageSummary) -> PageSummaryOut:
        return cls(id=str(summary.id), title=summary.title)


class ChecklistItemIO(BaseModel):
    text: str
    done: bool = False


class ChecklistIO(BaseModel):
    """Une checklist : un nom et ses éléments (celle d'une action du CRM)."""

    name: str
    items: list[ChecklistItemIO] = []

    @classmethod
    def of(cls, checklist: Checklist) -> ChecklistIO:
        return cls(name=checklist.name, items=[ChecklistItemIO(text=i.text, done=i.done) for i in checklist.items])

    def to_domain(self) -> Checklist:
        return Checklist(self.name, tuple(ChecklistItem(i.text, i.done) for i in self.items))


class CommentIO(BaseModel):
    """Un commentaire : sa date (« AAAA-MM-JJ HH:MM », heure de l'appareil qui l'écrit) et son texte, sans auteur."""

    date: str
    text: str

    @classmethod
    def of(cls, comment: Comment) -> CommentIO:
        return cls(date=comment.date, text=comment.text)

    def to_domain(self) -> Comment:
        return Comment(self.date, self.text)


class ColumnChangeIn(BaseModel):
    """Une colonne de la liste voulue (les étapes d'un CRM) : son nom, et le nom qu'elle portait (renommée) ;
    sans lui, une colonne neuve."""

    name: str
    was: str | None = None

    def to_domain(self) -> ColumnChange:
        return ColumnChange(self.name, self.was)


class SavedOut(BaseModel):
    """La réponse d'un enregistrement : la nouvelle version de la page."""

    version: str


class LoginIn(BaseModel):
    login: str = Field(max_length=64)
    password: str = Field(max_length=1024)


class SessionOut(BaseModel):
    login: str


class WorkspaceIn(BaseModel):
    name: str


class FoundPageOut(BaseModel):
    id: str
    title: str
    path: str


class PageTreeOut(BaseModel):
    id: str
    title: str
    has_children: bool
    children: list[PageTreeOut]

    @classmethod
    def of(cls, tree: PageTree) -> PageTreeOut:
        return cls(
            id=str(tree.page.id), title=tree.page.title, has_children=tree.has_children,
            children=[cls.of(c) for c in tree.children],
        )


class BranchItemOut(BaseModel):
    id: str
    title: str
    has_children: bool  # se déplie : une de ses sous-pages a elle-même des sous-pages


class BranchOut(BaseModel):
    """Une branche de l'arborescence : la page, et ses sous-pages qui ont elles-mêmes des sous-pages."""

    id: str
    title: str
    children: list[BranchItemOut]

    @classmethod
    def of(cls, branch: BranchView) -> BranchOut:
        return cls(
            id=str(branch.page.id), title=branch.page.title,
            children=[BranchItemOut(id=str(b.page.id), title=b.page.title, has_children=b.has_branches) for b in branch.children],
        )


class ExternalLinkOut(BaseModel):
    type: Literal["external"] = "external"
    url: str


class PageLinkOut(BaseModel):
    type: Literal["page"] = "page"
    page: str
    exists: bool


class FileLinkOut(BaseModel):
    type: Literal["file"] = "file"
    path: str
    exists: bool


LinkOut = ExternalLinkOut | PageLinkOut | FileLinkOut


def link_out(link: Link, missing: frozenset[PageId | str]) -> LinkOut:
    match link:
        case FileLink(path=path):
            return FileLinkOut(path=path, exists=path not in missing)
        case ExternalLink(url=url):
            return ExternalLinkOut(url=url)
        case PageLink(target=target):
            return PageLinkOut(page=str(target), exists=target not in missing)
    raise TypeError(f"lien non exposé : {type(link).__name__}")


class ConfigOut(BaseModel):
    colors: list[str]
    callout_kinds: list[str]


class MarkedPartOut(BaseModel):
    text: str
    mark: bool  # un des mots cherchés


class SearchResultOut(BaseModel):
    id: str
    title: str
    snippet: str
    title_parts: list[MarkedPartOut]  # le titre, les mots cherchés marqués (la règle de recherche reste au serveur)
    snippet_parts: list[MarkedPartOut]

    @classmethod
    def of(cls, match: SearchMatch, words: list[str]) -> SearchResultOut:
        parts = lambda text: [MarkedPartOut(text=t, mark=m) for t, m in marked(text, words)]  # noqa: E731
        return cls(
            id=str(match.page.id), title=match.page.title, snippet=match.snippet,
            title_parts=parts(match.page.title), snippet_parts=parts(match.snippet),
        )


class SpanOut(BaseModel):
    text: str
    marks: list[str]
    link: LinkOut | None = None

    @classmethod
    def of(cls, span: Span, missing: frozenset[PageId | str] = frozenset()) -> SpanOut:
        link = link_out(span.link, missing) if span.link else None
        return cls(text=span.text, marks=sorted(span.marks), link=link)


class ParagraphOut(BaseModel):
    type: Literal["paragraph"] = "paragraph"
    spans: list[SpanOut]


class HeadingOut(BaseModel):
    type: Literal["heading"] = "heading"
    level: int
    spans: list[SpanOut]


class BulletOut(BaseModel):
    type: Literal["bullet"] = "bullet"
    spans: list[SpanOut]
    children: list[ListItemOut]


class NumberedOut(BaseModel):
    type: Literal["numbered"] = "numbered"
    spans: list[SpanOut]
    children: list[ListItemOut]


ListItemOut = BulletOut | NumberedOut


class TodoOut(BaseModel):
    type: Literal["todo"] = "todo"
    checked: bool
    spans: list[SpanOut]


class QuoteOut(BaseModel):
    type: Literal["quote"] = "quote"
    spans: list[SpanOut]


class CalloutOut(BaseModel):
    type: Literal["callout"] = "callout"
    kind: str
    title: list[SpanOut]
    # None : non repliable ; sinon, replié ou non au départ.
    folded: bool | None
    blocks: list[BlockOut]


class CodeOut(BaseModel):
    type: Literal["code"] = "code"
    text: str


class DividerOut(BaseModel):
    type: Literal["divider"] = "divider"


class TableOut(BaseModel):
    """Un tableau de texte : en-tête et lignes de cellules (chacune une suite de segments), alignement de chaque colonne."""

    type: Literal["table"] = "table"
    header: list[list[SpanOut]]
    rows: list[list[list[SpanOut]]]
    aligns: list[str]


class ColumnsOut(BaseModel):
    """Un repère de colonnes : role « start », « column » (avec son titre) ou « end »."""

    type: Literal["columns"] = "columns"
    role: str
    title: str


class DefinitionsOut(BaseModel):
    """Adresses de liens écrites à part : à ne pas afficher."""

    type: Literal["definitions"] = "definitions"
    text: str


# Union des blocs exposés ; s'étend à chaque nouveau type.
BlockOut = (
    ParagraphOut
    | HeadingOut
    | BulletOut
    | NumberedOut
    | TodoOut
    | QuoteOut
    | CalloutOut
    | CodeOut
    | DividerOut
    | TableOut
    | ColumnsOut
    | DefinitionsOut
)
CalloutOut.model_rebuild()  # un callout contient des blocs, dont d'autres callouts


def block_out(block: Block, missing: frozenset[PageId | str] = frozenset()) -> BlockOut:
    """Un bloc pour l'écran ; un bloc qui en contient d'autres (puce, callout) les met en forme aussi."""
    spans_out = _spans_out(missing)
    match block:
        case BulletItem(spans=spans, children=children):
            return BulletOut(spans=spans_out(spans), children=[block_out(c, missing) for c in children])
        case NumberedItem(spans=spans, children=children):
            return NumberedOut(spans=spans_out(spans), children=[block_out(c, missing) for c in children])
        case Callout(kind=kind, title=title, blocks=blocks, folded=folded):
            return CalloutOut(
                kind=kind, title=spans_out(title), folded=folded, blocks=[block_out(b, missing) for b in blocks]
            )
    return _leaf_out(block, spans_out)


def _spans_out(missing: frozenset[PageId | str]) -> Callable[[tuple[Span, ...]], list[SpanOut]]:
    return lambda spans: [SpanOut.of(s, missing) for s in spans]


def _leaf_out(block: Block, spans_out: Callable[[tuple[Span, ...]], list[SpanOut]]) -> BlockOut:
    """Un bloc qui n'en contient pas d'autres."""
    match block:
        case Paragraph(spans=spans):
            return ParagraphOut(spans=spans_out(spans))
        case Heading(level=level, spans=spans):
            return HeadingOut(level=level, spans=spans_out(spans))
        case Todo(checked=checked, spans=spans):
            return TodoOut(checked=checked, spans=spans_out(spans))
        case Quote(spans=spans):
            return QuoteOut(spans=spans_out(spans))
        case CodeBlock(text=text):
            return CodeOut(text=text)
        case Divider():
            return DividerOut()
        case Table(header=header, rows=rows, aligns=aligns):
            return TableOut(
                header=[spans_out(cell) for cell in header],
                rows=[[spans_out(cell) for cell in row] for row in rows],
                aligns=list(aligns),
            )
        case ColumnMarker(role=role, title=title):
            return ColumnsOut(role=role, title=title)
        case LinkDefinitions(text=text):
            return DefinitionsOut(text=text)
    raise TypeError(f"bloc non exposé : {type(block).__name__}")


class SourceOut(BaseModel):
    markdown: str
    version: str

    @classmethod
    def of(cls, source: PageSource) -> SourceOut:
        return cls(markdown=source.markdown, version=source.version)


class SourceIn(BaseModel):
    markdown: str
    version: str


class TitleIn(BaseModel):
    title: str
    version: str


class TitleOut(BaseModel):
    title: str
    version: str


class PropertyOut(BaseModel):
    name: str
    value: str
    # False : propriété qui n'est pas du texte (liste, date…), affichée sans pouvoir être modifiée.
    editable: bool

    @classmethod
    def of(cls, prop: Property) -> PropertyOut:
        return cls(name=prop.name, value=prop.value, editable=prop.editable)


class VersionOut(BaseModel):
    id: str
    date: datetime
    author: str
    message: str


class OldPageOut(BaseModel):
    """Une ancienne version d'une page, à afficher sans la modifier."""

    title: str
    properties: list[PropertyOut]
    blocks: list[BlockOut]


class RestoreIn(BaseModel):
    # Version actuelle de la page (celle affichée) : refusé si elle a changé entre-temps.
    version: str


class AttachmentOut(BaseModel):
    path: str


class PropertyIn(BaseModel):
    name: str
    # None : retirer la propriété.
    value: str | None
    version: str


class PropertiesOut(BaseModel):
    properties: list[PropertyOut]
    version: str


class PurgeIn(BaseModel):
    """Entrées de la corbeille à supprimer pour de bon."""

    ids: list[str]


class TrashEntryOut(BaseModel):
    id: str
    original: str
    title: str
    deleted_at: str
    pages: int

    @classmethod
    def of(cls, entry: TrashEntry) -> TrashEntryOut:
        return cls(
            id=entry.id, original=str(entry.original), title=entry.title, deleted_at=entry.deleted_at, pages=entry.pages
        )


class LinkMarkdownOut(BaseModel):
    markdown: str


class ChildPageIn(BaseModel):
    title: str
    position: int
    version: str


class MonthlyPlanIn(BaseModel):
    month: str  # « AAAA-MM »
    position: int
    version: str


class WebImportOut(BaseModel):
    id: str
    title: str
    # Le contenu de la page a-t-il été récupéré ? Sinon, reason dit pourquoi.
    content_imported: bool
    reason: str | None
    # PDF : la transcription arrive en arrière-plan.
    pending: bool


class MoveIn(BaseModel):
    # Page sous laquelle ranger la page.
    parent: str


class ImportIn(BaseModel):
    url: str
    title: str
    position: int
    version: str


class BlockEditIn(BaseModel):
    action: Literal["insert", "replace", "delete", "move"]
    position: int
    markdown: str = ""
    offset: int = 0
    count: int = 1
    version: str

    def command(self) -> BlockEdit:
        match self.action:
            case "insert":
                return InsertBlock(self.position, self.markdown)
            case "replace":
                return ReplaceBlock(self.position, self.markdown, self.count)
            case "delete":
                return DeleteBlock(self.position)
            case "move":
                return MoveBlock(self.position, self.offset)


class PageOut(BaseModel):
    id: str
    title: str
    version: str
    blocks: list[BlockOut]
    # Markdown de chaque bloc de premier niveau, pour l'éditer.
    sources: list[str]
    breadcrumb: list[PageSummaryOut]
    children: list[PageSummaryOut]
    # Pages enfants sans lien dans le contenu : listées à part, sous les blocs.
    unlinked_children: list[PageSummaryOut]
    properties: list[PropertyOut]
    mindmap: bool = False  # une carte mentale : elle s'ouvre dans l'éditeur de carte
    crm: bool = False  # un CRM : il s'ouvre sur la liste de ses personnes
    crm_person: bool = False  # une personne d'un CRM : elle s'ouvre sur sa fiche
    crm_action: bool = False  # une action d'un CRM : une page, avec un lien vers son CRM
    crm_company: bool = False  # une entreprise d'un CRM : elle s'ouvre sur sa fiche
    transcript_pending: bool = False  # page importée d'un PDF : sa transcription arrive (la page se relit seule)

    @classmethod
    def of(cls, view: PageView) -> PageOut:
        return cls(
            id=str(view.page.id),
            title=view.page.title,
            version=view.page.version,
            blocks=[block_out(b, view.missing_pages | view.missing_files) for b in view.page.blocks],
            sources=list(view.page.block_sources),
            breadcrumb=[PageSummaryOut.of(s) for s in view.breadcrumb],
            children=[PageSummaryOut.of(s) for s in view.children],
            unlinked_children=[PageSummaryOut.of(s) for s in view.unlinked_children],
            properties=[PropertyOut.of(p) for p in view.page.properties],
            mindmap=is_mindmap(view.page),
            crm=is_crm(view.page),
            crm_person=is_person(view.page),
            crm_action=is_action(view.page),
            crm_company=is_company(view.page),
            transcript_pending=any(TRANSCRIPT_PENDING in source for source in view.page.block_sources),
        )

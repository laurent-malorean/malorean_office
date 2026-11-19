"""Contrats JSON de l'API et conversion depuis le domaine."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from wiki.application.use_cases import PageTree, PageView
from wiki.domain.model import (
    Block,
    BulletItem,
    Callout,
    CodeBlock,
    Divider,
    ExternalLink,
    Heading,
    Link,
    NumberedItem,
    PageSummary,
    Paragraph,
    Quote,
    Span,
    Todo,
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


class PageTreeOut(BaseModel):
    id: str
    title: str
    children: list[PageTreeOut]

    @classmethod
    def of(cls, tree: PageTree) -> PageTreeOut:
        return cls(id=str(tree.page.id), title=tree.page.title, children=[cls.of(c) for c in tree.children])


class ExternalLinkOut(BaseModel):
    type: Literal["external"] = "external"
    url: str


LinkOut = ExternalLinkOut


def link_out(link: Link) -> LinkOut:
    match link:
        case ExternalLink(url=url):
            return ExternalLinkOut(url=url)
    raise TypeError(f"lien non exposé : {type(link).__name__}")


class SpanOut(BaseModel):
    text: str
    marks: list[str]
    link: LinkOut | None = None

    @classmethod
    def of(cls, span: Span) -> SpanOut:
        return cls(text=span.text, marks=sorted(span.marks), link=link_out(span.link) if span.link else None)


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
    spans: list[SpanOut]


class CodeOut(BaseModel):
    type: Literal["code"] = "code"
    text: str


class DividerOut(BaseModel):
    type: Literal["divider"] = "divider"


# Union des blocs exposés ; s'étend à chaque nouveau type.
BlockOut = (
    ParagraphOut | HeadingOut | BulletOut | NumberedOut | TodoOut | QuoteOut | CalloutOut | CodeOut | DividerOut
)


def block_out(block: Block) -> BlockOut:
    match block:
        case Paragraph(spans=spans):
            return ParagraphOut(spans=[SpanOut.of(s) for s in spans])
        case Heading(level=level, spans=spans):
            return HeadingOut(level=level, spans=[SpanOut.of(s) for s in spans])
        case BulletItem(spans=spans, children=children):
            return BulletOut(spans=[SpanOut.of(s) for s in spans], children=[block_out(c) for c in children])
        case NumberedItem(spans=spans, children=children):
            return NumberedOut(spans=[SpanOut.of(s) for s in spans], children=[block_out(c) for c in children])
        case Todo(checked=checked, spans=spans):
            return TodoOut(checked=checked, spans=[SpanOut.of(s) for s in spans])
        case Quote(spans=spans):
            return QuoteOut(spans=[SpanOut.of(s) for s in spans])
        case Callout(kind=kind, title=title, spans=spans):
            return CalloutOut(kind=kind, title=[SpanOut.of(s) for s in title], spans=[SpanOut.of(s) for s in spans])
        case CodeBlock(text=text):
            return CodeOut(text=text)
        case Divider():
            return DividerOut()
    raise TypeError(f"bloc non exposé : {type(block).__name__}")


class PageOut(BaseModel):
    id: str
    title: str
    blocks: list[BlockOut]
    breadcrumb: list[PageSummaryOut]
    children: list[PageSummaryOut]

    @classmethod
    def of(cls, view: PageView) -> PageOut:
        return cls(
            id=str(view.page.id),
            title=view.page.title,
            blocks=[block_out(b) for b in view.page.blocks],
            breadcrumb=[PageSummaryOut.of(s) for s in view.breadcrumb],
            children=[PageSummaryOut.of(s) for s in view.children],
        )

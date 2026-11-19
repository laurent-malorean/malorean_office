"""Contrats JSON de l'API et conversion depuis le domaine."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from wiki.application.use_cases import PageTree, PageView
from wiki.domain.model import Block, BulletItem, Heading, NumberedItem, Paragraph, PageSummary, Span, Workspace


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


class SpanOut(BaseModel):
    text: str
    marks: list[str]

    @classmethod
    def of(cls, span: Span) -> SpanOut:
        return cls(text=span.text, marks=sorted(span.marks))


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

# Union des blocs exposés ; s'étend à chaque nouveau type.
BlockOut = ParagraphOut | HeadingOut | BulletOut | NumberedOut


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

"""Stockage en mémoire pour tester les couches au-dessus de la persistance."""

import hashlib
import re
from dataclasses import replace

from wiki.application.ports import LinkFix
from wiki.domain.crm import FICHE_FOLDERS
from wiki.application.ports import AlreadyExists, AttachmentNotFound, AttachmentTooLarge, PageNotFound, TrashEntryNotFound, VersionConflict, WorkspaceNotFound
from wiki.infrastructure.markdown_fs.page_formats import PAGE_FORMATS
from wiki.domain.model import InvalidPageId, Page, check_move, PageId, PageLink, PageText, linked_pages, page_text, PageSource, PageSummary, Paragraph, Property, Span, TrashEntry, Workspace


class InMemoryWorkspaceRepository:
    def __init__(self) -> None:
        self._workspaces: dict[str, Workspace] = {}
        self._pages: dict[tuple[str, PageId], Page] = {}
        self._sources: dict[tuple[str, PageId], str] = {}
        self._files: dict[tuple[str, str], bytes] = {}
        self._texts: dict[tuple[str, PageId], str] = {}
        self._typed: dict = {}  # contenu des pages d'un type (carte mentale, CRM…)
        self._trash: dict[tuple[str, str], tuple[TrashEntry, dict[PageId, Page]]] = {}
        self._intents: dict[str, dict[str, dict]] = {}  # le journal des gestes en cours, par workspace

    def add_page(self, workspace: str, page_id: str, title: str, text: str = "") -> None:
        pid = PageId.parse(page_id)
        if pid.parent is None:
            self._workspaces[workspace] = Workspace(workspace, pid)
        blocks = (Paragraph((Span(text),)),) if text else ()
        self._pages[(workspace, pid)] = Page(pid, title, blocks)

    def set_blocks(self, workspace: str, page_id: str, blocks: tuple) -> None:
        pid = PageId.parse(page_id)
        page = self._pages[(workspace, pid)]
        self._pages[(workspace, pid)] = Page(pid, page.title, blocks)

    def page_exists(self, workspace: str, page_id: PageId) -> bool:
        return (workspace, page_id) in self._pages or self._is_fiche_folder(workspace, page_id) and self.has_children(workspace, page_id)

    def _is_fiche_folder(self, workspace: str, page_id: PageId) -> bool:
        """Un dossier de fiches d'un CRM n'est pas une page : sous son CRM, il existe tant qu'il a des fiches."""
        return page_id.parent is not None and page_id.segments[-1] in FICHE_FOLDERS and (workspace, page_id.parent) in self._pages \
            and (workspace, page_id) not in self._pages

    def _check_container(self, workspace: str, page_id: PageId) -> None:
        if not self._is_fiche_folder(workspace, page_id):
            self.get_page(workspace, page_id)

    def list_workspaces(self) -> list[Workspace]:
        return sorted(self._workspaces.values(), key=lambda w: w.name)

    def get_workspace(self, name: str) -> Workspace:
        try:
            return self._workspaces[name]
        except KeyError:
            raise WorkspaceNotFound(name) from None

    def get_page(self, workspace: str, page_id: PageId) -> Page:
        self.get_workspace(workspace)
        try:
            page = self._pages[(workspace, page_id)]
        except KeyError:
            raise PageNotFound(str(page_id)) from None
        # Comme le vrai stockage : la version de la page est celle de son contenu.
        markdown = self._sources.get((workspace, page_id), "")
        return replace(page, version=_version(markdown), markdown=markdown)

    def list_children(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        self._check_container(workspace, page_id)
        return sorted(
            (p.summary for (ws, pid), p in self._pages.items() if ws == workspace and pid.parent == page_id),
            key=lambda s: s.title,
        )

    def has_children(self, workspace: str, page_id: PageId) -> bool:
        self._check_container(workspace, page_id)
        return any(ws == workspace and pid.parent == page_id for ws, pid in self._pages)

    def has_branches(self, workspace: str, page_id: PageId) -> bool:
        return any(self.has_children(workspace, c.id) for c in self.list_children(workspace, page_id))

    def prepare(self, workspace: str) -> None:
        self.get_workspace(workspace)

    def save_indexes(self) -> None:
        pass

    def _all(self, workspace: str) -> list[Page]:
        main_page = self.get_workspace(workspace).main_page
        return sorted((p for (ws, _), p in self._pages.items() if ws == workspace), key=lambda p: p.id != main_page)

    def page_titles(self, workspace: str) -> list[PageSummary]:
        return [p.summary for p in self._all(workspace)]

    def pages_with_folder(self, workspace: str, folder: str) -> list[PageId]:
        pages = self._all(workspace)
        parents = {p.id.parent for p in pages}
        return [p.id.parent for p in pages if p.id.segments[-1] == folder and p.id in parents]

    def links_of(self, workspace: str):
        return {p.id: tuple(linked_pages(p.blocks)) for p in self._all(workspace)}

    def linking_to(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        sources = [p.summary for p in self._all(workspace) if p.id != page_id and page_id in linked_pages(p.blocks)]
        return sorted(sources, key=lambda s: s.title.casefold())

    def page_texts(self, workspace: str) -> list[PageText]:
        return [PageText(p.summary, page_text(p.blocks)) for p in self._all(workspace)]

    def read_source(self, workspace: str, page_id: PageId) -> PageSource:
        self.get_workspace(workspace)
        if (workspace, page_id) not in self._pages:
            raise PageNotFound(str(page_id))
        markdown = self._sources.get((workspace, page_id), "")
        return PageSource(markdown, _version(markdown))

    def write_source(self, workspace: str, page_id: PageId, markdown: str, expected_version: str) -> PageSource:
        if self.read_source(workspace, page_id).version != expected_version:
            raise VersionConflict(str(page_id))
        self.set_chunks(workspace, str(page_id), tuple(c for c in markdown.split("\n\n") if c.strip()))
        self._sources[(workspace, page_id)] = markdown
        return self.read_source(workspace, page_id)


    def write_title(self, workspace: str, page_id: PageId, title: str, expected_version: str) -> PageSource:
        if self.read_source(workspace, page_id).version != expected_version:
            raise VersionConflict(str(page_id))
        page = self._pages[(workspace, page_id)]
        self._pages[(workspace, page_id)] = Page(page_id, title, page.blocks)
        self._sources[(workspace, page_id)] = self._sources.get((workspace, page_id), "") + " "
        return self.read_source(workspace, page_id)

    def save_attachment(self, workspace, page_id, name, content, max_bytes):
        self.get_page(workspace, page_id)
        data = content.read()
        if len(data) > max_bytes:
            raise AttachmentTooLarge(name)
        path = f"{page_id}/{name}"
        self._files[(workspace, path)] = data
        return path

    def attachment_markdown(self, source, path, text):
        return f"[{text}]({path})"

    def attachment_exists(self, workspace, path):
        return (workspace, path) in self._files

    def attachment_file(self, workspace, path):
        if (workspace, path) not in self._files:
            raise AttachmentNotFound(path)
        return self._files[(workspace, path)]

    def discard_attachment(self, workspace, path):
        del self._files[(workspace, path)]

    def page_from_text(self, workspace, page_id, text):
        self.get_page(workspace, page_id)
        header, _, body = text.removeprefix("---\n").partition("---\n")
        title = next((line[6:].strip() for line in header.splitlines() if line.startswith("title:")), str(page_id))
        return Page(page_id, title, (Paragraph((Span(body.strip()),)),), _version(text), (body.strip(),), body)

    def write_file(self, workspace, page_id, text, expected_version):
        if self.read_source(workspace, page_id).version != expected_version:
            raise VersionConflict(str(page_id))
        self._texts[(workspace, page_id)] = text
        self._sources[(workspace, page_id)] = text
        return self.read_source(workspace, page_id)

    def read_file(self, workspace, page_id):
        page = self.get_page(workspace, page_id)
        return self._texts.get((workspace, page_id), f"---\ntitle: {page.title}\n---\n{page.markdown}")

    def set_properties(self, workspace: str, page_id: str, properties: tuple) -> None:
        pid = PageId.parse(page_id)
        self._pages[(workspace, pid)] = replace(self._pages[(workspace, pid)], properties=properties)

    def write_property(self, workspace: str, page_id: PageId, name: str, value, expected_version: str) -> PageSource:
        if self.read_source(workspace, page_id).version != expected_version:
            raise VersionConflict(str(page_id))
        page = self._pages[(workspace, page_id)]
        kept = [p for p in page.properties if p.name != name]
        if value is not None:
            existing = [i for i, p in enumerate(page.properties) if p.name == name]
            kept.insert(existing[0] if existing else len(kept), Property(name, ", ".join(value) if isinstance(value, list) else value))
        self._pages[(workspace, page_id)] = replace(page, properties=tuple(kept))
        self._sources[(workspace, page_id)] = self._sources.get((workspace, page_id), "") + " "
        return self.read_source(workspace, page_id)

    def set_chunks(self, workspace: str, page_id: str, chunks: tuple[str, ...]) -> None:
        pid = PageId.parse(page_id)
        page = self._pages[(workspace, pid)]
        blocks = tuple(Paragraph(_spans(c)) for c in chunks)
        self._sources[(workspace, pid)] = "\n\n".join(chunks)
        self._pages[(workspace, pid)] = replace(
            page, blocks=blocks, version=_version(self._sources[(workspace, pid)]), block_sources=chunks
        )

    def write_blocks(self, workspace: str, page_id: PageId, chunks: tuple[str, ...], expected_version: str) -> PageSource:
        if self.read_source(workspace, page_id).version != expected_version:
            raise VersionConflict(str(page_id))
        self.set_chunks(workspace, str(page_id), chunks)
        return self.read_source(workspace, page_id)

    def create_page(self, workspace: str, page_id: PageId, title: str, markdown: str = "", properties=None) -> None:
        if page_id.parent is not None:
            self._check_container(workspace, page_id.parent)
        if (workspace, page_id) in self._pages:
            raise AlreadyExists(page_id.segments[-1])
        props = tuple(Property(k, ", ".join(v) if isinstance(v, list) else v) for k, v in (properties or {}).items())
        self._pages[(workspace, page_id)] = Page(page_id, title, (), properties=props)
        if markdown:
            self._sources[(workspace, page_id)] = markdown

    def discard_page(self, workspace: str, page_id: PageId) -> None:
        del self._pages[(workspace, page_id)]
        self._sources.pop((workspace, page_id), None)

    def blocks_of(self, workspace: str, page_id: PageId, markdown: str):
        return tuple(Paragraph(_spans(chunk)) for chunk in markdown.split("\n\n") if chunk.strip())

    def read_typed(self, workspace: str, page_id: PageId, page_type: str):
        page = self.get_page(workspace, page_id)
        if (workspace, page_id) in self._typed:
            return self._typed[(workspace, page_id)], page.version
        return PAGE_FORMATS[page_type].read(self._sources.get((workspace, page_id), "")), page.version

    def write_typed(self, workspace: str, page_id: PageId, page_type: str, content, expected_version: str) -> str:
        if self.get_page(workspace, page_id).version != expected_version:
            raise VersionConflict(str(page_id))
        self._typed[(workspace, page_id)] = content
        self._sources[(workspace, page_id)] = repr(content)  # la version suit le contenu
        return self.get_page(workspace, page_id).version

    def link_markdown(self, source: PageId, target: PageId, text: str) -> str:
        return f"[{text}]({target})"

    def fix_links(self, workspace: str, source: PageId, markdown: str) -> LinkFix:
        """Ici, un lien juste est l'identifiant de la page ; « /identifiant » est un lien à corriger."""
        fixed, broken = [], []

        def check(match: re.Match) -> str:
            href = match[1]
            target = href.removeprefix("/")
            if not self.page_exists(workspace, PageId.parse(target)):
                broken.append(href)
                return match[0]
            if href != target:
                fixed.append((href, target))
            return f"]({target})"

        markdown = re.sub(r"\]\(([^)\s]+)\)", check, markdown)
        return LinkFix(markdown, tuple(fixed), tuple(broken))

    def move_page(self, workspace: str, page_id: PageId, new_parent: PageId) -> PageId:
        """Comme le vrai stockage : la page part avec ses sous-pages, et les liens qui y mènent suivent."""
        check_move(page_id, new_parent)
        self.get_page(workspace, page_id)
        self.get_page(workspace, new_parent)
        if page_id.parent == new_parent:
            return page_id
        moved = new_parent.child(page_id.segments[-1])
        if (workspace, moved) in self._pages:
            raise AlreadyExists(moved.segments[-1])
        depth = len(page_id.segments)
        renamed = {
            pid: PageId(moved.segments + pid.segments[depth:])
            for (ws, pid) in list(self._pages)
            if ws == workspace and pid.segments[:depth] == page_id.segments
        }
        for store in (self._pages, self._sources, self._texts, self._typed):
            for old, new in renamed.items():
                if (workspace, old) in store:
                    value = store.pop((workspace, old))
                    store[(workspace, new)] = replace(value, id=new) if isinstance(value, Page) else value
        for (ws, pid), markdown in list(self._sources.items()):
            if ws != workspace:
                continue
            rewritten = re.sub(
                r"\]\(([^)\s]+)\)",
                lambda m: f"]({renamed.get(_parsed(m[1]), m[1])})",
                markdown,
            )
            if rewritten != markdown:
                self.write_source(workspace, pid, rewritten, _version(markdown))
        return moved

    def trash_page(self, workspace: str, page_id: PageId) -> TrashEntry:
        page = self.get_page(workspace, page_id)
        moved = {
            pid: p
            for (ws, pid), p in self._pages.items()
            if ws == workspace and pid.segments[: len(page_id.segments)] == page_id.segments
        }
        for pid in moved:
            del self._pages[(workspace, pid)]
        entry = TrashEntry(f"e{len(self._trash) + 1}", page_id, page.title, "2026-10-12T10:00:00", len(moved))
        self._trash[(workspace, entry.id)] = (entry, moved)
        return entry

    def list_trash(self, workspace: str) -> list[TrashEntry]:
        self.get_workspace(workspace)
        return [entry for (ws, _), (entry, _) in self._trash.items() if ws == workspace]

    def purge_trash(self, workspace: str, entry_id: str) -> None:
        if (workspace, entry_id) not in self._trash:
            raise TrashEntryNotFound(entry_id)
        del self._trash[(workspace, entry_id)]

    def restore_page(self, workspace: str, entry_id: str, parent_id: PageId) -> PageId:
        if (workspace, entry_id) not in self._trash:
            raise TrashEntryNotFound(entry_id)
        entry, moved = self._trash[(workspace, entry_id)]
        new_root = parent_id.child(entry.original.segments[-1])
        if (workspace, new_root) in self._pages:
            raise AlreadyExists(new_root.segments[-1])
        depth = len(entry.original.segments)
        for pid, p in moved.items():
            new_id = PageId(new_root.segments + pid.segments[depth:])
            self._pages[(workspace, new_id)] = Page(new_id, p.title, p.blocks)
        del self._trash[(workspace, entry_id)]
        return new_root

    def note_intent(self, workspace: str, intent) -> str:
        intents = self._intents.setdefault(workspace, {})
        intent_id = str(len(intents) + 1)
        intents[intent_id] = dict(intent)
        return intent_id

    def pending_intents(self, workspace: str):
        return list(self._intents.get(workspace, {}).items())

    def clear_intent(self, workspace: str, intent_id: str) -> None:
        self._intents.get(workspace, {}).pop(intent_id, None)

    def create_workspace(self, name: str, title: str) -> Workspace:
        if name in self._workspaces:
            raise AlreadyExists(name)
        self.add_page(name, name, title)
        return self._workspaces[name]


def _spans(chunk: str) -> tuple[Span, ...]:
    """Le texte d'un bloc, avec ses liens « [texte](identifiant de page) »."""
    spans, last = [], 0
    for match in re.finditer(r"\[([^\]]*)\]\(([^)\s]+)\)", chunk):
        try:
            link = PageLink(PageId.parse(match[2]))
        except InvalidPageId:
            continue
        spans += [Span(chunk[last : match.start()]), Span(match[1], link=link)]
        last = match.end()
    return tuple(s for s in [*spans, Span(chunk[last:])] if s.text) or (Span(chunk),)


def _parsed(href: str) -> PageId | None:
    try:
        return PageId.parse(href)
    except InvalidPageId:
        return None


def _version(markdown: str) -> str:
    return hashlib.sha256(markdown.encode()).hexdigest()[:16]


class InMemoryAccounts:
    def __init__(self, passwords: dict[str, str]) -> None:
        self._passwords = passwords

    def check(self, login: str, password: str) -> bool:
        return self._passwords.get(login) == password

    def session_stamp(self, login: str) -> str | None:
        password = self._passwords.get(login)
        return None if password is None else hashlib.sha256(password.encode()).hexdigest()[:16]


# Le jour des tests : l'horloge arrêtée des cas d'usage, et celle du navigateur dans les tests d'écran.
FIXED_DAY = "2026-10-27"


class FixedClock:
    """Une horloge arrêtée : le jour, et l'heure du jour (« AAAA-MM-JJ HH:MM »)."""

    def __init__(self, today: str = FIXED_DAY, at: str = "09:30") -> None:
        self._today, self._at = today, at

    def today(self) -> str:
        return self._today

    def now(self) -> str:
        return f"{self._today} {self._at}"

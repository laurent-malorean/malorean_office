"""Workspaces stockés en fichiers Markdown. Le wiki d'un workspace est dans son dossier wiki/ (le workspace
accueillera d'autres outils, chacun dans son dossier) :

    <racine>/<workspace>/wiki/<principale>.md        page principale (seul .md à la racine du wiki)
    <racine>/<workspace>/wiki/<principale>/<x>.md    enfants : les enfants de x.md sont dans x/
    <racine>/<workspace>/wiki/.corbeille/<entrée>/   pages supprimées : x.md, x/ et entry.json

Une page lue est gardée en mémoire tant que son fichier ne change pas (même date, taille et inode) :
une modification faite hors du wiki est vue à l'appel suivant. Un fichier modifié il y a moins de
deux secondes est relu à chaque fois (voir watched_file).
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import threading
from collections import OrderedDict
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, BinaryIO


from wiki.application.ports import (
    AlreadyExists,
    InvalidWorkspace,
    LinkFix,
    AttachmentNotFound,
    AttachmentTooLarge,
    PageNotFound,
    TrashEntryNotFound,
    VersionConflict,
    WorkspaceNotFound,
)
from wiki.domain.kanban import Board
from wiki.domain.mindmap import MindMap
from wiki.domain.model import Block, InvalidPageId, Page, PageId, PageOutline, PageSource, PageSummary, TrashEntry, Workspace
from wiki.domain.model import check_move
from wiki.infrastructure.markdown_fs.front_matter import read_properties, with_property, with_title, without_property
from wiki.infrastructure.markdown_fs.markdown_parser import parse_document, split_front_matter, split_header
from wiki.infrastructure.markdown_fs.markdown_writer import assemble
from wiki.infrastructure.markdown_fs.kanban_format import board_file, read_board
from wiki.infrastructure.markdown_fs.mindmap_format import mindmap_file, read_mindmap
from wiki.infrastructure.markdown_fs.page_links import file_href, fix_links, page_href, rebase_links, resolve_href
from wiki.infrastructure.watched_file import file_stamp

_EXTENSION = ".md"
WIKI = "wiki"  # dossier du wiki dans un workspace
_TRASH = ".corbeille"
_TRASH_META = "entry.json"
# Au-delà, les résumés (titres, liens, texte brut) lus le moins récemment sont oubliés.
_MAX_CACHED_PAGES = 5000
# Une page analysée pèse bien plus que son fichier : seules les dernières ouvertes sont gardées.
_MAX_OPEN_PAGES = 100
# À changer si le contenu d'un résumé change : un fichier d'un autre format est ignoré.
_OUTLINES_VERSION = 3


class _FileMemory:
    """Ce qu'on a tiré d'un fichier (page, titre), gardé tant que le fichier ne change pas ;
    au-delà de limit, le moins récemment utilisé est oublié."""

    def __init__(self, limit: int = _MAX_CACHED_PAGES) -> None:
        self._limit = limit
        self._items: OrderedDict[tuple[Path, PageId], tuple[tuple[int, int, int], Any]] = OrderedDict()
        self._lock = threading.Lock()  # les lectures, hors verrou d'écriture, se font en parallèle

    def __iter__(self):
        with self._lock:
            return iter(list(self._items))

    def get(self, key: tuple[Path, PageId], stamp: tuple[int, int, int] | None) -> Any:
        with self._lock:
            item = self._items.get(key)
            if stamp is None or item is None or item[0] != stamp:
                return None
            self._items.move_to_end(key)
            return item[1]

    def put(self, key: tuple[Path, PageId], stamp: tuple[int, int, int] | None, value: Any) -> None:
        with self._lock:
            if stamp is None:  # fichier tout juste modifié : à relire à chaque fois
                self._items.pop(key, None)
                return
            self._items[key] = (stamp, value)
            self._items.move_to_end(key)
            while len(self._items) > self._limit:
                self._items.popitem(last=False)

    def snapshot(self) -> list[tuple[tuple[Path, PageId], tuple[int, int, int], Any]]:
        with self._lock:
            return [(key, stamp, value) for key, (stamp, value) in self._items.items()]

    def forget(self, path: Path) -> None:
        """Oublie ce fichier et ceux de ses enfants."""
        folder = path.with_suffix("")
        with self._lock:
            for key in [key for key in self._items if key[0] == path or folder in key[0].parents]:
                del self._items[key]


class FileSystemWorkspaceRepository:
    def __init__(self, root: Path, outlines_file: Path | None = None) -> None:
        self._root = root.resolve()
        # Les résumés des pages, gardés d'un lancement à l'autre : seules les pages modifiées entre-temps sont relues.
        self._outlines_file = outlines_file
        # Vérifier la version puis écrire doit être indivisible entre deux requêtes simultanées.
        self._write_lock = threading.Lock()
        self._pages = _FileMemory(_MAX_OPEN_PAGES)  # pages lues
        self._titles = _FileMemory()  # titres seuls, pour les pages enfants
        self._outlines = _FileMemory()  # titres et liens seuls, pour l'arborescence
        self._load_outlines()

    def list_workspaces(self) -> list[Workspace]:
        workspaces = []
        for directory in sorted(self._root.iterdir()):
            if directory.name.startswith(".") or not (directory / WIKI).is_dir():
                continue
            try:
                workspaces.append(self._load_workspace(directory / WIKI))
            except InvalidWorkspace:
                continue
        return workspaces

    def get_workspace(self, name: str) -> Workspace:
        return self._load_workspace(self._workspace_dir(name))

    def get_page(self, workspace: str, page_id: PageId) -> Page:
        return self._load(self._page_file(workspace, page_id), page_id)

    def _load(self, path: Path, page_id: PageId) -> Page:
        stamp = file_stamp(path.stat())
        page = self._pages.get((path, page_id), stamp)
        if page is None:
            page = _read_page(path, page_id)
            self._pages.put((path, page_id), stamp, page)
        return page

    def outline(self, workspace: str) -> list[PageOutline]:
        """Un seul parcours des dossiers ; seul le résumé de chaque page est gardé en mémoire, pas son contenu."""
        directory = self._workspace_dir(workspace)
        main_page = self._load_workspace(directory).main_page
        outline: list[PageOutline] = []

        def visit(path: Path, page_id: PageId, stat: os.stat_result) -> None:
            outline.append(self._outline_of(path, page_id, stat))
            folder = path.with_suffix("")
            try:
                entries = sorted(os.scandir(folder), key=lambda entry: entry.name)
            except (FileNotFoundError, NotADirectoryError):
                return
            folder_is_link = folder.is_symlink()
            for entry in entries:
                child = Path(entry.path)
                # Un raccourci (fichier ou dossier) peut mener hors du wiki : vérifié ; le reste y est forcément.
                if (
                    entry.name.endswith(_EXTENSION)
                    and not entry.name.startswith(".")
                    and entry.is_file()
                    and (not (entry.is_symlink() or folder_is_link) or self._is_inside_root(child))
                ):
                    visit(child, page_id.child(child.stem), entry.stat())

        main_file = directory / f"{main_page.segments[0]}{_EXTENSION}"
        if not self._is_inside_root(main_file):
            raise PageNotFound(str(main_page))
        visit(main_file, main_page, main_file.stat())
        return outline

    def _outline_of(self, path: Path, page_id: PageId, stat: os.stat_result) -> PageOutline:
        stamp = file_stamp(stat)
        outline = self._outlines.get((path, page_id), stamp)
        if outline is None:
            page = self._pages.get((path, page_id), stamp) or _read_page(path, page_id)
            outline = page.outline
            self._outlines.put((path, page_id), stamp, outline)
        return outline

    def save_outlines(self) -> None:
        """Enregistre les résumés des pages pour le prochain lancement."""
        if self._outlines_file is None:
            return
        pages = [
            [path.relative_to(self._root).as_posix(), str(page_id), list(stamp), o.summary.title, [str(link) for link in o.links], o.text, list(o.files)]
            for (path, page_id), stamp, o in self._outlines.snapshot()
            if path.is_relative_to(self._root)
        ]
        temporary = self._outlines_file.with_name(f".{self._outlines_file.name}.tmp")
        temporary.write_text(json.dumps({"version": _OUTLINES_VERSION, "pages": pages}, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, self._outlines_file)

    def _load_outlines(self) -> None:
        """Absent, illisible ou d'un autre format : les pages seront simplement relues."""
        try:
            saved = json.loads(self._outlines_file.read_text(encoding="utf-8")) if self._outlines_file else None
            if not isinstance(saved, dict) or saved.get("version") != _OUTLINES_VERSION:
                return
            loaded = [
                (
                    (self._root / path, PageId.parse(page_id)),
                    (int(stamp[0]), int(stamp[1]), int(stamp[2])),
                    PageOutline(
                        PageSummary(PageId.parse(page_id), str(title)), tuple(PageId.parse(link) for link in links), str(text),
                        tuple(str(file) for file in files),
                    ),
                )
                for path, page_id, stamp, title, links, text, files in saved["pages"]
            ]
        except (OSError, ValueError, TypeError, KeyError, InvalidPageId):
            return
        for key, stamp, outline in loaded:
            self._outlines.put(key, stamp, outline)

    def _title_of(self, path: Path, page_id: PageId) -> str:
        """Le titre seul : l'en-tête suffit, sans analyser tout le Markdown de la page."""
        stamp = file_stamp(path.stat())
        page = self._pages.get((path, page_id), stamp)
        if page is not None:
            return page.title
        title = self._titles.get((path, page_id), stamp)
        if title is None:
            title = _title(_read_meta(path), path)
            self._titles.put((path, page_id), stamp, title)
        return title

    def _forget(self, path: Path) -> None:
        """Oublie la page de ce fichier et celles de ses enfants (envoyées à la corbeille, supprimées)."""
        self._pages.forget(path)
        self._titles.forget(path)
        self._outlines.forget(path)

    def read_source(self, workspace: str, page_id: PageId) -> PageSource:
        page = self._load(self._page_file(workspace, page_id), page_id)
        return PageSource(page.markdown, page.version)

    def read_file(self, workspace: str, page_id: PageId) -> str:
        return self._page_file(workspace, page_id).read_text(encoding="utf-8")

    def blocks_of(self, workspace: str, page_id: PageId, markdown: str) -> tuple[Block, ...]:
        return parse_document(markdown, resolve_link=lambda href: resolve_href(page_id, href))[0]

    def board_of(self, markdown: str) -> Board:
        return read_board(markdown)

    def read_board(self, workspace: str, page_id: PageId) -> tuple[Board, str]:
        raw = self._page_file(workspace, page_id).read_bytes()
        return read_board(raw.decode("utf-8")), _version(raw)

    def write_board(self, workspace: str, page_id: PageId, board: Board, expected_version: str) -> str:
        return self._rewrite(workspace, page_id, expected_version, lambda text: board_file(text, board)).version

    def read_mindmap(self, workspace: str, page_id: PageId) -> tuple[MindMap, str]:
        raw = self._page_file(workspace, page_id).read_bytes()
        return read_mindmap(raw.decode("utf-8")), _version(raw)

    def write_mindmap(self, workspace: str, page_id: PageId, mindmap: MindMap, expected_version: str) -> str:
        return self._rewrite(workspace, page_id, expected_version, lambda text: mindmap_file(text, mindmap)).version

    def write_source(self, workspace: str, page_id: PageId, markdown: str, expected_version: str) -> PageSource:
        def replace_body(text: str) -> str:
            header, _ = split_header(text)
            body = markdown.strip("\n")
            return header + (body + "\n" if body else "")

        return self._rewrite(workspace, page_id, expected_version, replace_body)

    def write_blocks(
        self, workspace: str, page_id: PageId, chunks: tuple[str, ...], expected_version: str
    ) -> PageSource:
        return self.write_source(workspace, page_id, assemble(chunks), expected_version)

    def write_title(self, workspace: str, page_id: PageId, title: str, expected_version: str) -> PageSource:
        def replace_title(text: str) -> str:
            header, body = split_header(text)
            return with_title(header, title) + body

        return self._rewrite(workspace, page_id, expected_version, replace_title)

    def page_from_text(self, workspace: str, page_id: PageId, text: str) -> Page:
        path = self._page_file(workspace, page_id)
        meta, body = split_front_matter(text)
        blocks, chunks = parse_document(body, resolve_link=lambda href: resolve_href(page_id, href))
        return Page(page_id, _title(meta, path), blocks, _version(text.encode()), chunks, body, read_properties(meta))

    def write_file(self, workspace: str, page_id: PageId, text: str, expected_version: str) -> PageSource:
        return self._rewrite(workspace, page_id, expected_version, lambda _: text)

    def write_property(
        self, workspace: str, page_id: PageId, name: str, value: str | None, expected_version: str
    ) -> PageSource:
        def replace_property(text: str) -> str:
            header, body = split_header(text)
            return (without_property(header, name) if value is None else with_property(header, name, value)) + body

        return self._rewrite(workspace, page_id, expected_version, replace_property)

    def create_page(
        self, workspace: str, page_id: PageId, title: str, markdown: str = "", properties: Mapping[str, str] = {}
    ) -> None:
        """Crée le fichier de la page, avec son titre et son contenu, en une seule écriture."""
        if page_id.parent is None:
            raise InvalidWorkspace("un workspace n'a qu'une page principale")
        parent_file = self._page_file(workspace, page_id.parent)
        folder = parent_file.with_suffix("")
        name = page_id.segments[-1]
        with self._write_lock:
            if folder.is_dir() and any(entry.stem.lower() == name.lower() for entry in folder.iterdir()):
                raise AlreadyExists(name)
            folder.mkdir(exist_ok=True)
            body = markdown.strip("\n")
            header = with_title("", title)
            for key, value in properties.items():
                header = with_property(header, key, value)
            _write_atomically(folder / f"{name}{_EXTENSION}", header + (body + "\n" if body else ""))

    def discard_page(self, workspace: str, page_id: PageId) -> None:
        path = self._page_file(workspace, page_id)
        with self._write_lock:
            path.unlink()
            self._forget(path)
            folder = path.parent
            if not any(folder.iterdir()):
                folder.rmdir()

    # --- Pièces jointes : rangées dans le dossier de la page, comme ses pages enfants ---

    def save_attachment(self, workspace: str, page_id: PageId, name: str, content: BinaryIO, max_bytes: int) -> str:
        directory = self._workspace_dir(workspace)
        folder = self._page_file(workspace, page_id).with_suffix("")
        created = not folder.exists()
        folder.mkdir(exist_ok=True)
        temporary = folder / f".{secrets.token_hex(8)}.envoi"
        try:
            size = 0
            with temporary.open("wb") as out:
                while chunk := content.read(1 << 20):  # au fil de l'envoi : un gros fichier ne charge pas la mémoire
                    size += len(chunk)
                    if size > max_bytes:
                        raise AttachmentTooLarge(name)
                    out.write(chunk)
            with self._write_lock:
                final = folder / _free_name(folder, name)
                os.replace(temporary, final)
        except BaseException:
            temporary.unlink(missing_ok=True)
            if created and not any(folder.iterdir()):
                folder.rmdir()
            raise
        return final.relative_to(directory).as_posix()

    def attachment_file(self, workspace: str, path: str) -> Path:
        """Le fichier joint désigné par son chemin dans le workspace ; AttachmentNotFound sinon
        (pages, fichiers cachés et chemins hors du workspace exclus)."""
        directory = self._workspace_dir(workspace)
        parts = path.split("/")
        if not path or any(part in ("", ".", "..") or part.startswith(".") for part in parts):
            raise AttachmentNotFound(path)
        file = directory.joinpath(*parts)
        if file.suffix.lower() == _EXTENSION or not file.is_file() or not file.resolve().is_relative_to(directory.resolve()):
            raise AttachmentNotFound(path)
        return file

    def attachment_exists(self, workspace: str, path: str) -> bool:
        try:
            self.attachment_file(workspace, path)
        except (AttachmentNotFound, WorkspaceNotFound, InvalidWorkspace):
            return False
        return True

    def discard_attachment(self, workspace: str, path: str) -> None:
        file = self.attachment_file(workspace, path)
        with self._write_lock:
            file.unlink()
            if not any(file.parent.iterdir()):
                file.parent.rmdir()

    def attachment_markdown(self, source: PageId, path: str, text: str) -> str:
        escaped = text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
        return f"[{escaped}]({file_href(source, path)})"

    def link_markdown(self, source: PageId, target: PageId, text: str) -> str:
        escaped = text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
        return f"[{escaped}]({page_href(source, target)})"

    def fix_links(self, workspace: str, source: PageId, markdown: str) -> LinkFix:
        return fix_links(markdown, source, lambda page: self.page_exists(workspace, page))

    def trash_page(self, workspace: str, page_id: PageId) -> TrashEntry:
        path = self._page_file(workspace, page_id)
        folder = path.with_suffix("")
        with self._write_lock:
            try:
                title = _title(_read_meta(path), path)
            except FileNotFoundError:  # déjà supprimée par une requête simultanée
                raise PageNotFound(str(page_id)) from None
            deleted_at = datetime.now(UTC)
            entry_id = f"{deleted_at:%Y%m%dT%H%M%S%f}-{page_id.segments[-1]}"
            entry_dir = self._workspace_dir(workspace) / _TRASH / entry_id
            entry_dir.mkdir(parents=True)
            try:
                os.replace(path, entry_dir / path.name)
                if folder.is_dir():
                    os.replace(folder, entry_dir / folder.name)
                # En dernier : une entrée n'existe dans la corbeille qu'avec sa fiche.
                (entry_dir / _TRASH_META).write_text(
                    json.dumps({"original": str(page_id), "title": title, "deleted_at": deleted_at.isoformat()}),
                    encoding="utf-8",
                )
            except BaseException:
                # Échec en cours de route : tout revient à sa place, rien ne reste dans la corbeille.
                for moved, origin in ((entry_dir / path.name, path), (entry_dir / folder.name, folder)):
                    if moved.exists():
                        os.replace(moved, origin)
                shutil.rmtree(entry_dir, ignore_errors=True)
                raise
            if not any(path.parent.iterdir()):  # dossier des enfants devenu vide
                path.parent.rmdir()
            self._forget(path)
        return self._trash_entry(entry_dir)

    def list_trash(self, workspace: str) -> list[TrashEntry]:
        trash = self._workspace_dir(workspace) / _TRASH
        if not trash.is_dir():
            return []
        entries = [self._trash_entry(d) for d in trash.iterdir() if (d / _TRASH_META).is_file()]
        return sorted(entries, key=lambda e: e.id, reverse=True)

    def purge_trash(self, workspace: str, entry_id: str) -> None:
        """Supprime pour de bon une entrée de la corbeille : la page, ses enfants et leurs pièces jointes."""
        entry_dir = self._workspace_dir(workspace) / _TRASH / entry_id
        if not entry_id or entry_id.startswith(".") or "/" in entry_id:
            raise TrashEntryNotFound(entry_id)
        with self._write_lock:
            if not (entry_dir / _TRASH_META).is_file():
                raise TrashEntryNotFound(entry_id)
            shutil.rmtree(entry_dir)

    def restore_page(self, workspace: str, entry_id: str, parent_id: PageId) -> PageId:
        entry_dir = self._workspace_dir(workspace) / _TRASH / entry_id
        if not entry_id or entry_id.startswith(".") or "/" in entry_id:
            raise TrashEntryNotFound(entry_id)
        with self._write_lock:
            try:
                original = self._trash_entry(entry_dir).original
            except (FileNotFoundError, NotADirectoryError):  # absente, ou déjà restaurée par une requête simultanée
                raise TrashEntryNotFound(entry_id) from None
            # Sous le verrou : la page parente peut avoir été supprimée entre-temps.
            folder = self._page_file(workspace, parent_id).with_suffix("")
            name = original.segments[-1]
            if folder.is_dir() and any(
                entry.name.lower() in (name.lower(), f"{name}{_EXTENSION}".lower()) for entry in folder.iterdir()
            ):
                raise AlreadyExists(name)
            folder.mkdir(exist_ok=True)
            page_file = f"{name}{_EXTENSION}"
            moves = [(entry_dir / page_file, folder / page_file), (entry_dir / name, folder / name)]
            try:
                for source, destination in moves:
                    if source.exists():
                        os.replace(source, destination)
                (entry_dir / _TRASH_META).unlink()
            except BaseException:
                # Échec en cours de route : l'entrée reste entière dans la corbeille, restaurable plus tard.
                for source, destination in moves:
                    if destination.exists() and not source.exists():
                        os.replace(destination, source)
                if not any(folder.iterdir()):
                    folder.rmdir()
                raise
            # Ce qui reste (fichiers ajoutés par le système, comme .DS_Store) n'empêche pas la restauration.
            shutil.rmtree(entry_dir, ignore_errors=True)
            restored = parent_id.child(name)
            if restored != original:
                self._rebase_links(folder / f"{name}{_EXTENSION}", original, restored)
        return restored

    def move_page(self, workspace: str, page_id: PageId, new_parent: PageId) -> PageId:
        """Range la page (avec ses sous-pages et ses pièces jointes) sous new_parent, et récrit les liens du
        workspace qui la concernent pour qu'ils mènent toujours aux mêmes pages et aux mêmes fichiers."""
        check_move(page_id, new_parent)
        with self._write_lock:
            source = self._page_file(workspace, page_id)
            parent_file = self._page_file(workspace, new_parent)
            if page_id.parent == new_parent:
                return page_id
            name = page_id.segments[-1]
            folder = parent_file.with_suffix("")
            if folder.is_dir() and any(
                entry.name.lower() in (name.lower(), f"{name}{_EXTENSION}".lower()) for entry in folder.iterdir()
            ):
                raise AlreadyExists(name)
            folder.mkdir(exist_ok=True)
            moves = [(source, folder / source.name), (source.with_suffix(""), folder / name)]
            for origin, destination in moves:
                if origin.exists():
                    os.replace(origin, destination)
            if not any(source.parent.iterdir()):
                source.parent.rmdir()
            self._forget(source)
            moved = new_parent.child(name)
            self._rebase_links(folder / source.name, page_id, moved)
            self._rebase_links_to(workspace, page_id, moved)
        return moved

    def _rebase_links_to(self, workspace: str, original: PageId, moved: PageId) -> None:
        """Les autres pages du workspace : leurs liens vers la page déplacée (ou ses sous-pages, ses pièces
        jointes) sont récrits ; leur propre place ne change pas. Seules les pages qui en ont sont relues, trouvées
        d'après leur résumé."""
        directory = self._workspace_dir(workspace)
        folder = "/".join(original.segments)
        for outline in self.outline(workspace):
            page_id = outline.summary.id
            if page_id == moved or moved in page_id.lineage:
                continue  # la page déplacée et ses sous-pages : déjà récrites
            cites = any(target == original or original in target.lineage for target in outline.links) or any(
                file.startswith(f"{folder}/") for file in outline.files
            )
            if not cites:
                continue
            file = directory.joinpath(*page_id.segments).with_suffix(_EXTENSION)
            if file.is_symlink():
                continue  # raccourci : on ne remplace pas ce qu'il désigne
            try:
                raw = file.read_text(encoding="utf-8")
                header, body = split_header(raw)
                rebased = rebase_links(body, page_id, page_id, (original, moved))
                if rebased != body:
                    _write_atomically(file, header + rebased)
                    self._forget(file)
            except (UnicodeDecodeError, OSError):
                continue

    def _rebase_links(self, path: Path, original: PageId, restored: PageId) -> None:
        """Une page restaurée ailleurs : ses liens, et ceux de ses enfants, sont récrits depuis leur nouvelle place.
        Les fichiers cachés (ou dans un dossier caché) et ceux qui ne sont pas en UTF-8 ne sont pas des pages : ignorés.
        Une page qu'on ne peut pas récrire garde ses liens : la restauration, elle, est faite."""
        folder = path.with_suffix("")
        children = (child.relative_to(folder) for child in sorted(folder.rglob(f"*{_EXTENSION}")))
        pages = [(path, restored)] + [
            (folder / child, PageId(restored.segments + child.with_suffix("").parts))
            for child in children
            if not any(part.startswith(".") for part in child.parts)
        ]
        for file, page_id in pages:
            if file.is_symlink() or not self._is_inside_root(file):
                continue  # raccourci : on ne lit ni ne remplace ce qu'il désigne, peut-être hors du wiki
            old_id = PageId(original.segments + page_id.segments[len(restored.segments) :])
            try:
                raw = file.read_text(encoding="utf-8")
                header, body = split_header(raw)
                rebased = rebase_links(body, old_id, page_id, (original, restored))
                if rebased != body:
                    _write_atomically(file, header + rebased)
            except (UnicodeDecodeError, OSError):
                continue  # la page est restaurée ; seuls ses liens restent à reprendre à la main

    def _trash_entry(self, entry_dir: Path) -> TrashEntry:
        meta = json.loads((entry_dir / _TRASH_META).read_text(encoding="utf-8"))
        pages = sum(1 for f in entry_dir.rglob(f"*{_EXTENSION}") if not f.name.startswith("."))
        return TrashEntry(entry_dir.name, PageId.parse(meta["original"]), meta["title"], meta["deleted_at"], pages)

    def create_workspace(self, name: str, title: str) -> Workspace:
        with self._write_lock:
            # Comparaison sans casse : certains systèmes de fichiers ne distinguent pas les majuscules.
            if any(entry.name.lower() == name.lower() for entry in self._root.iterdir()):
                raise AlreadyExists(name)
            directory = self._root / name / WIKI
            directory.mkdir(parents=True)
            _write_atomically(directory / f"{name}{_EXTENSION}", with_title("", title))
        return self.get_workspace(name)

    def _rewrite(
        self, workspace: str, page_id: PageId, expected_version: str, transform: Callable[[str], str]
    ) -> PageSource:
        path = self._page_file(workspace, page_id)
        with self._write_lock:
            raw = path.read_bytes()
            if _version(raw) != expected_version:
                raise VersionConflict(str(page_id))
            _write_atomically(path, transform(raw.decode("utf-8")))
        return self.read_source(workspace, page_id)

    def page_exists(self, workspace: str, page_id: PageId) -> bool:
        try:
            self._page_file(workspace, page_id)
        except (WorkspaceNotFound, PageNotFound, InvalidWorkspace):
            return False
        return True

    def list_children(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        folder = self._page_file(workspace, page_id).with_suffix("")
        if not folder.is_dir():
            return []
        children = [
            PageSummary(page_id.child(file.stem), self._title_of(file, page_id.child(file.stem)))
            for file in folder.iterdir()
            if _is_page_file(file) and self._is_inside_root(file)
        ]
        return sorted(children, key=lambda child: child.title.casefold())

    def has_children(self, workspace: str, page_id: PageId) -> bool:
        folder = self._page_file(workspace, page_id).with_suffix("")
        try:
            with os.scandir(folder) as entries:
                return any(
                    entry.name.endswith(_EXTENSION) and not entry.name.startswith(".") and entry.is_file()
                    and (not entry.is_symlink() or self._is_inside_root(Path(entry.path)))
                    for entry in entries
                )
        except (FileNotFoundError, NotADirectoryError):
            return False

    def _workspace_dir(self, name: str) -> Path:
        """Le dossier du wiki du workspace : pages, pièces jointes et corbeille."""
        if not name or name.startswith(".") or "/" in name or "\\" in name:
            raise WorkspaceNotFound(name)
        directory = self._root / name / WIKI
        if not directory.is_dir():
            raise WorkspaceNotFound(name)
        return directory

    def _load_workspace(self, directory: Path) -> Workspace:
        """directory : le dossier du wiki ; le workspace est le dossier qui le contient."""
        name = directory.parent.name
        main_files = [f for f in directory.iterdir() if _is_page_file(f)]
        if len(main_files) != 1:
            raise InvalidWorkspace(f"{name} : {len(main_files)} page(s) principale(s) au lieu d'une")
        return Workspace(name, PageId((main_files[0].stem,)))

    def _page_file(self, workspace: str, page_id: PageId) -> Path:
        directory = self._workspace_dir(workspace)
        workspace_entity = self._load_workspace(directory)
        if page_id.segments[0] != workspace_entity.main_page.segments[0]:
            raise PageNotFound(str(page_id))
        # Chaque ancêtre doit exister : un dossier sans page du même nom est ignoré.
        for ancestor in page_id.lineage:
            path = directory.joinpath(*ancestor.segments).with_suffix(_EXTENSION)
            if not path.is_file() or not self._is_inside_root(path):
                raise PageNotFound(str(page_id))
        return path

    def _is_inside_root(self, path: Path) -> bool:
        return path.resolve().is_relative_to(self._root)


def _free_name(folder: Path, name: str) -> str:
    """Le nom, ou, s'il est pris (sans tenir compte des majuscules), « nom 1.ext », « nom 2.ext »… comme Obsidian."""
    taken = {entry.name.lower() for entry in folder.iterdir()}
    stem, dot, extension = name.rpartition(".") if "." in name.lstrip(".") else (name, "", "")
    candidate, n = name, 0
    while candidate.lower() in taken:
        n += 1
        candidate = f"{stem} {n}{dot}{extension}"
    return candidate


def _read_page(path: Path, page_id: PageId) -> Page:
    raw = path.read_bytes()
    meta, body = split_front_matter(raw.decode("utf-8"))
    blocks, chunks = parse_document(body, resolve_link=lambda href: resolve_href(page_id, href))
    return Page(page_id, _title(meta, path), blocks, _version(raw), chunks, body, read_properties(meta))


def _version(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()[:16]


def _write_atomically(path: Path, text: str) -> None:
    """Écrit dans un fichier temporaire puis le substitue : jamais de fichier à moitié écrit."""
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def _is_page_file(path: Path) -> bool:
    return path.is_file() and path.suffix == _EXTENSION and not path.name.startswith(".")


def _read_meta(path: Path) -> dict:
    meta, _ = split_front_matter(path.read_text(encoding="utf-8"))
    return meta


def _title(meta: dict, path: Path) -> str:
    title = meta.get("title")
    return str(title) if title else path.stem

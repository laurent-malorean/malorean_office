"""Workspaces stockés en fichiers Markdown.

    <racine>/<workspace>/<principale>.md        page principale (seul .md à la racine du workspace)
    <racine>/<workspace>/<principale>/<x>.md    enfants : les enfants de x.md sont dans x/
    <racine>/<workspace>/.corbeille/<entrée>/   pages supprimées : x.md, x/ et entry.json

Une page lue est gardée en mémoire tant que son fichier ne change pas (même date, taille et inode) :
une modification faite hors du wiki est vue à l'appel suivant. Un fichier modifié il y a moins de
deux secondes est relu à chaque fois (voir watched_file).
"""

from __future__ import annotations

import hashlib
import json
import re
import os
import shutil
import threading
from collections import OrderedDict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from wiki.application.ports import (
    AlreadyExists,
    InvalidWorkspace,
    PageNotFound,
    TrashEntryNotFound,
    VersionConflict,
    WorkspaceNotFound,
)
from wiki.domain.model import Page, PageId, PageSource, PageSummary, TrashEntry, Workspace
from wiki.infrastructure.markdown_fs.markdown_parser import parse_document, split_front_matter, split_header
from wiki.infrastructure.markdown_fs.markdown_writer import assemble
from wiki.infrastructure.markdown_fs.page_links import page_href, rebase_links, resolve_page_href
from wiki.infrastructure.watched_file import file_stamp

_EXTENSION = ".md"
_TRASH = ".corbeille"
_TRASH_META = "entry.json"
# Au-delà, les pages lues le moins récemment sont oubliées.
_MAX_CACHED_PAGES = 5000


class _FileMemory:
    """Ce qu'on a tiré d'un fichier (page, titre), gardé tant que le fichier ne change pas ;
    au-delà de _MAX_CACHED_PAGES, le moins récemment utilisé est oublié."""

    def __init__(self) -> None:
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
            while len(self._items) > _MAX_CACHED_PAGES:
                self._items.popitem(last=False)

    def forget(self, path: Path) -> None:
        """Oublie ce fichier et ceux de ses enfants."""
        folder = path.with_suffix("")
        with self._lock:
            for key in [key for key in self._items if key[0] == path or folder in key[0].parents]:
                del self._items[key]


class FileSystemWorkspaceRepository:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()
        # Vérifier la version puis écrire doit être indivisible entre deux requêtes simultanées.
        self._write_lock = threading.Lock()
        self._pages = _FileMemory()  # pages lues
        self._titles = _FileMemory()  # titres seuls, pour l'arborescence et les pages enfants

    def list_workspaces(self) -> list[Workspace]:
        workspaces = []
        for directory in sorted(self._root.iterdir()):
            if not directory.is_dir() or directory.name.startswith("."):
                continue
            try:
                workspaces.append(self._load_workspace(directory))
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
            raw = path.read_bytes()
            meta, body = split_front_matter(raw.decode("utf-8"))
            blocks, chunks = parse_document(body, resolve_link=lambda href: resolve_page_href(page_id, href))
            page = Page(page_id, _title(meta, path), blocks, _version(raw), chunks, body)
            self._pages.put((path, page_id), stamp, page)
        return page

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

    def read_source(self, workspace: str, page_id: PageId) -> PageSource:
        page = self._load(self._page_file(workspace, page_id), page_id)
        return PageSource(page.markdown, page.version)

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

    def create_page(self, workspace: str, page_id: PageId, title: str, markdown: str = "") -> None:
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
            _write_atomically(folder / f"{name}{_EXTENSION}", with_title("", title) + (body + "\n" if body else ""))

    def discard_page(self, workspace: str, page_id: PageId) -> None:
        path = self._page_file(workspace, page_id)
        with self._write_lock:
            path.unlink()
            self._forget(path)
            folder = path.parent
            if not any(folder.iterdir()):
                folder.rmdir()

    def link_markdown(self, source: PageId, target: PageId, text: str) -> str:
        escaped = text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
        return f"[{escaped}]({page_href(source, target)})"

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
            directory = self._root / name
            directory.mkdir()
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

    def _workspace_dir(self, name: str) -> Path:
        if not name or name.startswith(".") or "/" in name or "\\" in name:
            raise WorkspaceNotFound(name)
        directory = self._root / name
        if not directory.is_dir():
            raise WorkspaceNotFound(name)
        return directory

    def _load_workspace(self, directory: Path) -> Workspace:
        main_files = [f for f in directory.iterdir() if _is_page_file(f)]
        if len(main_files) != 1:
            raise InvalidWorkspace(
                f"{directory.name} : {len(main_files)} page(s) principale(s) au lieu d'une"
            )
        return Workspace(directory.name, PageId((main_files[0].stem,)))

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


_TITLE_LINE = re.compile(r"^title\s*:")


def with_title(header: str, title: str) -> str:
    """En-tête avec ce titre : la ligne « title » est remplacée sur place, le reste est conservé tel quel."""
    title_line = yaml.safe_dump({"title": title}, allow_unicode=True, width=10**9).strip()
    if not header:
        return f"---\n{title_line}\n---\n"
    lines = header.rstrip("\n").split("\n")
    inner = lines[1:-1]
    for i, line in enumerate(inner):
        if _TITLE_LINE.match(line):
            end = i + 1
            while end < len(inner) and inner[end][:1] in (" ", "\t"):  # suite d'une valeur sur plusieurs lignes
                end += 1
            inner[i:end] = [title_line]
            break
    else:
        inner.insert(0, title_line)
    return "\n".join([lines[0], *inner, lines[-1]]) + "\n"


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

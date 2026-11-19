"""Base du stockage en fichiers Markdown : où sont les workspaces et les pages, ce qui en est gardé en mémoire tant
que les fichiers ne changent pas, et l'écriture d'une page sous le verrou (version vérifiée, fichier jamais à moitié
écrit). Les autres rôles du dépôt (pages, résumés, pièces jointes, liens, corbeille, déplacement, pages typées)
s'appuient dessus ; ils sont réunis dans repository.py."""

from __future__ import annotations

import hashlib
import os
import threading
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path
from typing import Any

from wiki.application.ports import AlreadyExists, InvalidWorkspace, PageNotFound, VersionConflict, WorkspaceNotFound
from wiki.domain.model import Block, FileLink, Link, Page, PageId, PageLink, PageSource, Workspace, InvalidPageId
from wiki.domain.obsidian_links import closest
from wiki.infrastructure.markdown_fs.file_names import FileNames
from wiki.infrastructure.markdown_fs.front_matter import read_properties, with_title
from wiki.infrastructure.markdown_fs.markdown_parser import NameResolver, parse_document, split_front_matter
from wiki.infrastructure.markdown_fs.obsidian_links import has_obsidian_links
from wiki.infrastructure.markdown_fs.page_links import resolve_href
from wiki.infrastructure.watched_file import file_stamp

_EXTENSION = ".md"
WIKI = "wiki"  # dossier du wiki dans un workspace
_TRASH = ".corbeille"
_TRASH_META = "entry.json"
# Une page analysée pèse bien plus que son fichier : seules les dernières ouvertes sont gardées (par workspace).
_MAX_OPEN_PAGES = 100


class _FileMemory:
    """Ce qu'on a tiré d'un fichier (page, titre), gardé tant que le fichier ne change pas ;
    au-delà de limit, le moins récemment utilisé est oublié."""

    def __init__(self, limit: int | None = None) -> None:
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
            while self._limit is not None and len(self._items) > self._limit:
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


class WorkspaceMemory:
    """Ce que le wiki garde en mémoire d'un workspace, à lui seul : un autre workspace, si gros soit-il, n'y touche pas.
    links et texts : les index des liens et du texte (indexes.py), créés à leur premier usage ; names : les noms des
    pages et des pièces jointes, pour les liens Obsidian (file_names.py), créés au premier lien Obsidian lu."""

    def __init__(self) -> None:
        # Pages lues, pour les ouvrir : (page, génération des noms qui a servi à ses liens Obsidian, None sans eux).
        self.pages = _FileMemory(_MAX_OPEN_PAGES)
        self.names: FileNames | None = None
        self.titles = _FileMemory()  # titres seuls, pour les pages enfants
        self.page_titles: Any = None  # les titres de toutes les pages, pour choisir une page (indexes.py)
        self.links: Any = None
        self.texts: Any = None
        # Vérifier la version puis écrire doit être indivisible entre deux requêtes simultanées sur ce workspace ; une
        # écriture longue (un déplacement) n'attend que celles de son workspace.
        self.write_lock = threading.Lock()


class WikiFiles:
    def __init__(self, root: Path, keep_indexes: bool = False) -> None:
        self._root = root.resolve()
        # Les index de chaque workspace, gardés d'un lancement à l'autre dans son dossier : seules les pages modifiées
        # entre-temps sont relues.
        self._keep_indexes = keep_indexes
        self._root_lock = threading.Lock()  # la création d'un workspace compare son nom à tous les autres
        self._memories: dict[str, WorkspaceMemory] = {}
        self._memories_lock = threading.Lock()

    def _write_lock_of(self, workspace: str) -> threading.Lock:
        return self._memory(workspace).write_lock

    def _memory(self, workspace: str) -> WorkspaceMemory:
        with self._memories_lock:
            return self._memories.setdefault(workspace, WorkspaceMemory())

    def _memory_of(self, path: Path) -> WorkspaceMemory:
        """La mémoire du workspace d'un fichier (racine/<workspace>/wiki/…) ; ses chemins partent de la racine."""
        return self._memory(path.relative_to(self._root).parts[0])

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

    def create_workspace(self, name: str, title: str) -> Workspace:
        with self._root_lock:
            # Comparaison sans casse : certains systèmes de fichiers ne distinguent pas les majuscules.
            if any(entry.name.lower() == name.lower() for entry in self._root.iterdir()):
                raise AlreadyExists(name)
            directory = self._root / name / WIKI
            directory.mkdir(parents=True)
            _write_atomically(directory / f"{name}{_EXTENSION}", with_title("", title))
        return self.get_workspace(name)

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

    def _load(self, path: Path, page_id: PageId) -> Page:
        """La page lue, gardée tant que son fichier ne change pas ; avec des liens Obsidian, tant que les noms du
        workspace ne changent pas non plus (une page créée plus près change ce qu'ils désignent)."""
        stamp = file_stamp(path.stat())
        memory = self._memory_of(path)
        kept = memory.pages.get((path, page_id), stamp)
        if kept is not None:
            page, generation = kept
            if generation is None or generation == self._names(path).refresh():
                return page
        page, generation = self._read_page(path, page_id)
        memory.pages.put((path, page_id), stamp, (page, generation))
        return page

    def _read_page(self, path: Path, page_id: PageId) -> tuple[Page, int | None]:
        """La page lue dans son fichier, sans la garder, et la génération des noms qui a servi à ses liens Obsidian."""
        raw = path.read_bytes()
        meta, body = split_front_matter(raw.decode("utf-8"))
        blocks, chunks, generation = self._parse(path, page_id, body)
        return Page(page_id, _title(meta, path), blocks, _version(raw), chunks, body, read_properties(meta)), generation

    def _parse(self, path: Path, page_id: PageId, body: str) -> tuple[tuple[Block, ...], tuple[str, ...], int | None]:
        """Les blocs du Markdown d'une page (fichier path), et la génération des noms qui a servi à ses liens Obsidian
        (None : elle n'en a pas)."""
        if not has_obsidian_links(body):
            blocks, chunks = parse_document(body, resolve_link=lambda href: resolve_href(page_id, href))
            return blocks, chunks, None
        names = self._names(path)
        generation = names.refresh()
        blocks, chunks = parse_document(
            body, resolve_link=lambda href: resolve_href(page_id, href), resolve_name=_name_resolver(names, page_id)
        )
        return blocks, chunks, generation

    def _names(self, path: Path) -> FileNames:
        """Les noms du workspace d'un fichier (racine/<workspace>/wiki/…)."""
        return self._names_of(path.relative_to(self._root).parts[0])

    def _names_of(self, workspace: str) -> FileNames:
        memory = self._memory(workspace)
        if memory.names is None:
            memory.names = FileNames(self._workspace_dir(workspace))
        return memory.names

    def _title_of(self, path: Path, page_id: PageId) -> str:
        """Le titre seul : l'en-tête suffit, sans analyser tout le Markdown de la page."""
        stamp = file_stamp(path.stat())
        memory = self._memory_of(path)
        kept = memory.pages.get((path, page_id), stamp)
        if kept is not None:
            return kept[0].title
        title = memory.titles.get((path, page_id), stamp)
        if title is None:
            title = _title(_read_meta(path), path)
            memory.titles.put((path, page_id), stamp, title)
        return title

    def _forget(self, path: Path) -> None:
        """Oublie la page de ce fichier et celles de ses enfants (envoyées à la corbeille, supprimées). Les index, eux,
        voient au parcours suivant ce qui a changé ou disparu."""
        memory = self._memory_of(path)
        memory.pages.forget(path)
        memory.titles.forget(path)

    def _rewrite(
        self, workspace: str, page_id: PageId, expected_version: str, transform: Callable[[str], str]
    ) -> PageSource:
        path = self._page_file(workspace, page_id)
        with self._write_lock_of(workspace):
            raw = path.read_bytes()
            if _version(raw) != expected_version:
                raise VersionConflict(str(page_id))
            _write_atomically(path, transform(raw.decode("utf-8")))
        return self.read_source(workspace, page_id)


def _name_resolver(names: FileNames, source: PageId) -> NameResolver:
    """Ce que désigne le nom d'un lien Obsidian de la page source : la page la plus proche de ce nom, sinon la pièce
    jointe (un fichier inclus, « ![[…]] », cherche d'abord une pièce jointe). Aucune : un lien cassé vers la sous-page de
    ce nom ; rien pour un fichier inclus."""

    def page(parts: tuple[str, ...]) -> Link | None:
        wanted = (*parts[:-1], parts[-1].removesuffix(_EXTENSION))
        found = closest(source, wanted, names.pages_named(wanted[-1]))
        return PageLink(PageId(found)) if found else None

    def file(parts: tuple[str, ...]) -> Link | None:
        found = closest(source, parts, names.files_named(parts[-1]))
        return FileLink("/".join(found)) if found else None

    def resolve(name: str, embed: bool) -> Link | None:
        parts = tuple(part for part in name.split("/") if part)
        if not parts or any(part in (".", "..") for part in parts):
            return None
        found = (file(parts) or page(parts)) if embed else (page(parts) or file(parts))
        if found or embed:
            return found
        try:
            return PageLink(source.child(parts[-1].removesuffix(_EXTENSION)))
        except InvalidPageId:
            return None

    return resolve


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

"""Ce que le wiki sait de toutes les pages d'un workspace, découpé par intention, et propre à chaque workspace :

- les titres (choisir une page par son titre, l'arborescence) : le titre de chaque page, lu dans l'en-tête de son
  fichier seulement quand il a changé ;
- l'index des liens (les pages qui pointent ici, le déplacement d'une page) : les liens de chaque page, et à l'envers ;
- l'index du texte (la recherche) : le titre et le texte de chaque page, sans mise en forme, et les mêmes déjà en
  minuscules sans accents : une recherche ne replie que ses propres mots.

Chaque index se tient à jour au parcours des fichiers : seules les pages modifiées depuis sont relues. Avec
keep_indexes, il est gardé d'un lancement à l'autre dans le dossier du workspace (<workspace>/.index/), hors de son
wiki et de son historique."""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from wiki.application.ports import PageNotFound
from wiki.domain.search import normalize
from wiki.domain.model import InvalidPageId, Page, PageId, PageSummary, PageText, file_links, linked_pages, page_text
from wiki.infrastructure.markdown_fs.files import WikiFiles, _EXTENSION, _title, _write_atomically
from wiki.infrastructure.markdown_fs.markdown_parser import split_front_matter
from wiki.infrastructure.markdown_fs.obsidian_links import has_obsidian_links
from wiki.infrastructure.watched_file import file_stamp

_INDEX_FOLDER = ".index"  # dans le dossier du workspace, à côté de son wiki
_INDEX_VERSION = 3  # à changer si le contenu d'un index change : un fichier d'un autre format est ignoré
_HEAD = 4096  # le début d'un fichier, où est son en-tête (titre)

Stamp = tuple[int, int, int] | None
Scanned = list[tuple[PageId, Path, Stamp]]


class _Index:
    """Pour chaque page : son empreinte de fichier et ce que l'index en garde (payload). refresh relit seulement les
    pages nouvelles ou modifiées, et oublie celles qui ont disparu."""

    def __init__(self, file: Path | None) -> None:
        self._file = file
        self._lock = threading.Lock()
        self.entries: dict[PageId, tuple[Stamp, tuple]] = self._load()

    def refresh(self, scanned: Scanned, read: Callable[[Path, PageId], tuple]) -> bool:
        """Rend vrai si quelque chose a changé."""
        with self._lock:
            changed = False
            for page_id, path, stamp in scanned:
                entry = self.entries.get(page_id)
                if stamp is None or entry is None or entry[0] != stamp:
                    payload = read(path, page_id)
                    changed = changed or entry is None or entry[1] != payload
                    self.entries[page_id] = (stamp, payload)
            present = {page_id for page_id, _, _ in scanned}
            for gone in [page_id for page_id in self.entries if page_id not in present]:
                del self.entries[gone]
                changed = True
            return changed

    def stale(self, scanned: Scanned) -> set[PageId]:
        """Les pages à relire : nouvelles, modifiées, ou modifiées à l'instant (empreinte pas encore sûre)."""
        with self._lock:
            return {
                page_id for page_id, _, stamp in scanned
                if stamp is None or (entry := self.entries.get(page_id)) is None or entry[0] != stamp
            }

    def save(self) -> None:
        if self._file is None:
            return
        with self._lock:
            pages = [[str(page_id), list(stamp), *payload] for page_id, (stamp, payload) in self.entries.items() if stamp]
        self._file.parent.mkdir(exist_ok=True)
        _write_atomically(self._file, json.dumps({"version": _INDEX_VERSION, "pages": pages}, ensure_ascii=False))

    def _load(self) -> dict[PageId, tuple[Stamp, tuple]]:
        """Absent, illisible ou d'un autre format : les pages seront simplement relues."""
        try:
            saved = json.loads(self._file.read_text(encoding="utf-8")) if self._file else None
            if not isinstance(saved, dict) or saved.get("version") != _INDEX_VERSION:
                return {}
            return {
                PageId.parse(page_id): ((int(stamp[0]), int(stamp[1]), int(stamp[2])), self._decode(payload))
                for page_id, stamp, *payload in saved["pages"]
            }
        except (OSError, ValueError, TypeError, KeyError, IndexError, InvalidPageId):
            return {}

    def _decode(self, payload: list) -> tuple:
        return tuple(payload)


class LinkIndex(_Index):
    """Les liens de chaque page : (titre, pages liées dans l'ordre de leur premier lien, pièces jointes citées, vrai si
    elle a des liens Obsidian), et à l'envers, pour chaque page, celles qui pointent vers elle. Ce que désigne un lien
    Obsidian dépend des noms du workspace : names_generation est la génération des noms qui a servi."""

    def __init__(self, file: Path | None) -> None:
        super().__init__(file)
        self.backlinks: dict[PageId, set[PageId]] = {}
        self.names_generation: int | None = None  # lu d'un lancement précédent : inconnue
        self._rebuild()

    def obsidian_pages(self) -> list[PageId]:
        """Les pages qui ont des liens Obsidian."""
        with self._lock:
            return [page_id for page_id, (_, payload) in self.entries.items() if payload[3]]

    def forget_obsidian_links(self, generation: int) -> None:
        """Les noms du workspace ont changé depuis generation : les pages à liens Obsidian seront relues."""
        if generation == self.names_generation:
            return
        with self._lock:
            for page_id in [page_id for page_id, (_, payload) in self.entries.items() if payload[3]]:
                del self.entries[page_id]
        self.names_generation = generation

    def refresh(self, scanned: Scanned, read: Callable[[Path, PageId], tuple]) -> bool:
        changed = super().refresh(scanned, read)
        if changed:
            self._rebuild()
        return changed

    def _rebuild(self) -> None:
        backlinks: dict[PageId, set[PageId]] = {}
        for source, (_, (_, links, _, _)) in self.entries.items():
            for target in links:
                backlinks.setdefault(target, set()).add(source)
        self.backlinks = backlinks

    def _decode(self, payload: list) -> tuple:
        title, links, files, obsidian = payload
        return (str(title), tuple(PageId.parse(link) for link in links), tuple(str(file) for file in files), bool(obsidian))

    def save(self) -> None:
        if self._file is None:
            return
        with self._lock:
            pages = [
                [str(page_id), list(stamp), title, [str(link) for link in links], list(files), obsidian]
                for page_id, (stamp, (title, links, files, obsidian)) in self.entries.items() if stamp
            ]
        self._file.parent.mkdir(exist_ok=True)
        _write_atomically(self._file, json.dumps({"version": _INDEX_VERSION, "pages": pages}, ensure_ascii=False))

    def citing(self, original: PageId) -> list[PageId]:
        """Les pages qui citent cette page, une de ses sous-pages, ou une pièce jointe rangée dans son dossier."""
        folder = "/".join(original.segments) + "/"
        cited = {target for target in self.backlinks if target == original or original in target.lineage}
        sources = {source for target in cited for source in self.backlinks[target]}
        sources |= {page_id for page_id, (_, (_, _, files, _)) in self.entries.items() if any(f.startswith(folder) for f in files)}
        return sorted(sources, key=str)


class TitleIndex(_Index):
    """Le titre de chaque page, pour la choisir par son titre."""

    def _decode(self, payload: list) -> tuple:
        (title,) = payload
        return (str(title),)


class TextIndex(_Index):
    """Le titre et le texte (sans mise en forme) de chaque page, et les mêmes en minuscules sans accents."""

    def _decode(self, payload: list) -> tuple:
        title, text, folded_title, folded_text = payload
        return (str(title), str(text), str(folded_title), str(folded_text))


class IndexFiles(WikiFiles):
    # --- Les titres ---

    def page_titles(self, workspace: str) -> list[PageSummary]:
        scanned = self._scan(workspace)
        index = self._titles_index(workspace)
        index.refresh(scanned, lambda path, page_id: (_head_title(path),))
        return [PageSummary(page_id, index.entries[page_id][1][0]) for page_id, _, _ in scanned]

    def _titles_index(self, workspace: str) -> TitleIndex:
        memory = self._memory(workspace)
        if memory.page_titles is None:
            memory.page_titles = TitleIndex(self._index_file(workspace, "titres"))
        return memory.page_titles

    # --- Les dossiers ---

    def pages_with_folder(self, workspace: str, folder: str) -> list[PageId]:
        """Un seul parcours des dossiers (ni fichier lu, ni fichier compté : environ 2 000 dossiers pour 100 000 pages)."""
        directory = self._workspace_dir(workspace)
        main_page = self._load_workspace(directory).main_page
        found: list[PageId] = []

        def walk(path: Path, page_id: PageId) -> None:
            try:
                names = sorted(e.name for e in os.scandir(path) if e.is_dir(follow_symlinks=False) and not e.name.startswith("."))
            except (FileNotFoundError, NotADirectoryError):
                return
            for name in names:
                if name == folder:
                    found.append(page_id)
                walk(path / name, page_id.child(name))

        walk(directory / main_page.segments[0], main_page)
        return found

    # --- Les liens ---

    def links_of(self, workspace: str) -> Mapping[PageId, tuple[PageId, ...]]:
        index = self._links(workspace)
        return {page_id: links for page_id, (_, (_, links, _, _)) in index.entries.items()}

    def linking_to(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        index = self._links(workspace)
        sources = [s for s in index.backlinks.get(page_id, ()) if s != page_id]
        return sorted((PageSummary(s, index.entries[s][1][0]) for s in sources), key=lambda p: p.title.casefold())

    def _links(self, workspace: str, scanned: Scanned | None = None) -> LinkIndex:
        memory = self._memory(workspace)
        if memory.links is None:
            memory.links = LinkIndex(self._index_file(workspace, "liens"))
        self._follow_names(workspace, memory.links)
        memory.links.refresh(self._scan(workspace) if scanned is None else scanned, self._read_links)
        return memory.links

    def _follow_names(self, workspace: str, links: LinkIndex) -> None:
        """Des pages ont des liens Obsidian : si les noms du workspace ont changé, elles sont relues."""
        if links.obsidian_pages():
            links.forget_obsidian_links(self._names_of(workspace).refresh())

    def _read_links(self, path: Path, page_id: PageId) -> tuple:
        return _links_payload(self._load(path, page_id))

    # --- Le texte ---

    def page_texts(self, workspace: str) -> list[PageText]:
        index = self._texts(workspace)
        return [
            PageText(PageSummary(page_id, title), text, folded_title, folded_text)
            for page_id, (_, (title, text, folded_title, folded_text)) in index.entries.items()
        ]

    def _texts(self, workspace: str, scanned: Scanned | None = None) -> TextIndex:
        memory = self._memory(workspace)
        if memory.texts is None:
            memory.texts = TextIndex(self._index_file(workspace, "textes"))
        memory.texts.refresh(self._scan(workspace) if scanned is None else scanned, self._read_text)
        return memory.texts

    def _read_text(self, path: Path, page_id: PageId) -> tuple:
        return _text_payload(self._load(path, page_id))

    # --- Préparer et garder ---

    def prepare(self, workspace: str) -> None:
        """Les deux index du workspace à jour d'un seul parcours, chaque page modifiée analysée une fois pour les deux
        (au lancement du wiki : le premier affichage n'attend pas cette lecture)."""
        scanned = self._scan(workspace)
        memory = self._memory(workspace)
        if memory.links is None:
            memory.links = LinkIndex(self._index_file(workspace, "liens"))
        if memory.texts is None:
            memory.texts = TextIndex(self._index_file(workspace, "textes"))
        self._follow_names(workspace, memory.links)
        stale = memory.links.stale(scanned) | memory.texts.stale(scanned)
        payloads = {}  # ce que chaque index garde des pages à relire : bien plus léger que les pages analysées
        for page_id, path, _ in scanned:
            if page_id in stale:
                page, _ = self._read_page(path, page_id)
                payloads[page_id] = (_links_payload(page), _text_payload(page))
        memory.links.refresh(scanned, lambda path, page_id: payloads[page_id][0])
        memory.texts.refresh(scanned, lambda path, page_id: payloads[page_id][1])
        self._titles_index(workspace).refresh(scanned, lambda path, page_id: (_head_title(path),))

    def save_indexes(self) -> None:
        """Enregistre les index de chaque workspace, chacun dans son dossier."""
        with self._memories_lock:
            memories = list(self._memories.values())
        for memory in memories:
            for index in (memory.page_titles, memory.links, memory.texts):
                if index is not None:
                    index.save()

    def _index_file(self, workspace: str, name: str) -> Path | None:
        return self._root / workspace / _INDEX_FOLDER / f"{name}.json" if self._keep_indexes else None

    # --- Le parcours des fichiers ---

    def _scan(self, workspace: str) -> Scanned:
        """Toutes les pages du workspace, chacune avant ses enfants, avec l'empreinte de leur fichier ; un seul parcours
        des dossiers, aucun fichier lu."""
        directory = self._workspace_dir(workspace)
        main_page = self._load_workspace(directory).main_page
        scanned: Scanned = []

        def visit(path: Path, page_id: PageId, stat: os.stat_result) -> None:
            scanned.append((page_id, path, file_stamp(stat)))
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
        return scanned


def _links_payload(page: Page) -> tuple:
    files = tuple(sorted(file_links(page.blocks)))
    return (page.title, tuple(linked_pages(page.blocks)), files, has_obsidian_links(page.markdown))


def _text_payload(page: Page) -> tuple:
    text = page_text(page.blocks)
    return (page.title, text, normalize(page.title), normalize(text))


def _head_title(path: Path) -> str:
    """Le titre d'une page, lu dans son en-tête au début du fichier ; le nom du fichier s'il n'en a pas."""
    with path.open(encoding="utf-8", errors="replace") as file:
        head = file.read(_HEAD)
        if head.startswith("---") and "\n---" not in head[3:]:
            head += file.read()  # en-tête plus long que le début lu : le fichier entier
    meta, _ = split_front_matter(head)
    return _title(meta, path)

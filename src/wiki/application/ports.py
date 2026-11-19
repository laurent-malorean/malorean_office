"""Interfaces que l'infrastructure doit implémenter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from typing import Any, BinaryIO
from typing import Protocol

from wiki.domain.model import Block, Page, PageId, PageSource, PageText, PageSummary, TrashEntry, Workspace


class WorkspaceNotFound(LookupError):
    pass


class PageNotFound(LookupError):
    pass


class InvalidWorkspace(Exception):
    """Le contenu stocké ne respecte pas la structure d'un workspace."""


class AlreadyExists(Exception):
    """Une page ou un workspace porte déjà ce nom à cet endroit."""


class TrashEntryNotFound(LookupError):
    pass


class PropertyNotFound(LookupError):
    pass


class AttachmentNotFound(LookupError):
    pass


class VersionNotFound(LookupError):
    pass


class AttachmentTooLarge(Exception):
    """Le fichier joint dépasse la taille permise."""


class FetchError(Exception):
    """Le document d'une adresse n'a pas pu être téléchargé ; le message s'adresse à l'utilisateur.
    status : la réponse du site (401, 403, 404…), ou None s'il n'a pas répondu."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class InvalidAddress(FetchError):
    """Ce n'est pas une adresse web (http ou https)."""


class ForbiddenAddress(FetchError):
    """Adresse du réseau local (la machine, la box, les appareils de la maison) : jamais téléchargée."""


@dataclass
class Download:
    """Un document téléchargé, dans un fichier temporaire fermé avec le bloc « with »."""

    content: BinaryIO
    content_type: str
    filename: str

    def __enter__(self) -> Download:
        return self

    def __exit__(self, *exc: object) -> None:
        self.content.close()


@dataclass(frozen=True)
class Version:
    """Une version enregistrée d'une page : quand, par qui, pourquoi."""

    id: str
    date: datetime
    author: str
    message: str


class History(Protocol):
    def record(self, workspace: str, author: str, message: str, pages: Sequence[PageId] | None = None) -> str | None:
        """Enregistre l'état du workspace comme une version ; None s'il n'a pas changé. pages : les pages
        modifiées, seules à vérifier (avec leurs pièces jointes) ; None : tout le workspace."""
        ...

    def versions(self, workspace: str, page_id: PageId, limit: int = 100) -> list[Version]: ...

    def page_at(self, workspace: str, page_id: PageId, version_id: str) -> str:
        """Le fichier de la page (en-tête compris) tel qu'il était dans cette version."""
        ...


@dataclass(frozen=True)
class PageChange:
    """Une page a été créée, modifiée ou supprimée (par le wiki, à la main ou dans Obsidian). page : None quand
    l'opération touche plusieurs pages (déplacement, corbeille) ; author : qui l'a faite par le wiki, None si elle n'a
    été vue que sur le disque."""

    workspace: str
    page: PageId | None
    author: str | None = None


class PageChanges(Protocol):
    def changes(self) -> AsyncIterator[PageChange]:
        """Les changements de pages, au fur et à mesure, tant qu'on les lit."""
        ...


class Transcriber(Protocol):
    def transcribe(self, path: Any) -> str:
        """Le texte du document en Markdown ; une erreur si le fichier ne peut pas être lu."""
        ...


class Clock(Protocol):
    """La date et l'heure du wiki : les cas d'usage ne les lisent jamais ailleurs, pour qu'un test puisse les fixer."""

    def today(self) -> str:
        """Le jour, « AAAA-MM-JJ »."""
        ...

    def now(self) -> str:
        """Le jour et l'heure, « AAAA-MM-JJ HH:MM »."""
        ...


class Background(Protocol):
    """Lance une tâche longue sans faire attendre la personne (ou l'IA) qui l'a demandée."""

    def run(self, task: Callable[[], None]) -> None: ...


class Fetcher(Protocol):
    def fetch(self, url: str, max_bytes: int) -> Download:
        """FetchError si l'adresse n'est pas une adresse web publique ou ne répond pas ;
        AttachmentTooLarge au-delà de max_bytes."""
        ...


class VersionConflict(Exception):
    """La page a changé depuis la version sur laquelle la modification a été faite."""


class Accounts(Protocol):
    """Les comptes autorisés à se connecter."""

    def check(self, login: str, password: str) -> bool: ...

    def session_stamp(self, login: str) -> str | None:
        """Marque inscrite dans les sessions du compte : elle change avec le mot de passe ;
        None si le compte n'existe pas. Une session dont la marque ne correspond plus est refusée."""
        ...


class RevokedSessions(Protocol):
    """Sessions fermées (déconnexion) avant leur expiration."""

    def revoke(self, session_id: str, expires: int) -> None: ...

    def is_revoked(self, session_id: str) -> bool: ...


@dataclass(frozen=True)
class ApiKey:
    """Une clé d'API ne donne accès qu'à ses workspaces ; le premier sert par défaut."""

    name: str
    workspaces: tuple[str, ...]

    def __post_init__(self) -> None:
        if isinstance(self.workspaces, str):
            object.__setattr__(self, "workspaces", (self.workspaces,))

    @property
    def workspace(self) -> str:
        """Le workspace par défaut."""
        return self.workspaces[0]


class ApiKeys(Protocol):
    """Les clés d'API (accès des IA) ; identify rend la clé reconnue, ou None."""

    def identify(self, key: str) -> ApiKey | None: ...


@dataclass(frozen=True)
class LinkFix:
    """Markdown aux liens corrigés : fixed, les liens corrigés (écrit, correction) ; broken, ceux qui mènent
    à des pages qui n'existent pas."""

    markdown: str
    fixed: tuple[tuple[str, str], ...] = ()
    broken: tuple[str, ...] = ()


class Workspaces(Protocol):
    """Les workspaces : les lister, en ouvrir un, en créer un."""

    def list_workspaces(self) -> list[Workspace]:
        """Workspaces valides uniquement."""
        ...

    def get_workspace(self, name: str) -> Workspace: ...

    def create_workspace(self, name: str, title: str) -> Workspace:
        """Crée le workspace et sa page principale ; AlreadyExists si le nom est pris."""
        ...


class PageStore(Protocol):
    """Les pages : les lire, les écrire (version vérifiée), les créer, leurs enfants."""

    def get_page(self, workspace: str, page_id: PageId) -> Page: ...

    def page_exists(self, workspace: str, page_id: PageId) -> bool: ...

    def list_children(self, workspace: str, page_id: PageId) -> list[PageSummary]: ...

    def has_children(self, workspace: str, page_id: PageId) -> bool:
        """Sans lire les sous-pages."""
        ...

    def has_branches(self, workspace: str, page_id: PageId) -> bool:
        """Une de ses sous-pages a-t-elle elle-même des sous-pages ? Sans lire les sous-pages."""
        ...

    def read_source(self, workspace: str, page_id: PageId) -> PageSource: ...

    def read_file(self, workspace: str, page_id: PageId) -> str:
        """Le fichier Markdown entier de la page, en-tête (titre, propriétés) compris."""
        ...

    def write_source(self, workspace: str, page_id: PageId, markdown: str, expected_version: str) -> PageSource:
        """Remplace le Markdown de la page ; VersionConflict si elle a changé depuis expected_version."""
        ...

    def write_blocks(
        self, workspace: str, page_id: PageId, chunks: tuple[str, ...], expected_version: str
    ) -> PageSource:
        """Remplace le contenu par ces blocs (Markdown de chacun) ; VersionConflict comme write_source."""
        ...

    def write_file(self, workspace: str, page_id: PageId, text: str, expected_version: str) -> PageSource:
        """Remplace tout le fichier (en-tête compris) ; VersionConflict comme write_source."""
        ...

    def write_title(self, workspace: str, page_id: PageId, title: str, expected_version: str) -> PageSource:
        """Change le titre sans changer l'identifiant de la page ; VersionConflict comme write_source."""
        ...

    def write_property(
        self, workspace: str, page_id: PageId, name: str, value: str | None, expected_version: str
    ) -> PageSource:
        """Ajoute ou change une propriété texte, ou la retire (value None) ; VersionConflict comme write_source."""
        ...

    def create_page(
        self, workspace: str, page_id: PageId, title: str, markdown: str = "", properties: Mapping[str, str] = {}
    ) -> None:
        """Crée une page sous sa page parente, avec son contenu et ses propriétés, en une fois ;
        AlreadyExists si une page voisine porte ce nom."""
        ...

    def discard_page(self, workspace: str, page_id: PageId) -> None:
        """Défait la création d'une page qui vient d'être créée (sans passer par la corbeille)."""
        ...

    def page_from_text(self, workspace: str, page_id: PageId, text: str) -> Page:
        """La page que donnerait ce contenu de fichier (en-tête compris) : pour afficher une ancienne version."""
        ...

    def blocks_of(self, workspace: str, page_id: PageId, markdown: str) -> tuple[Block, ...]:
        """Ce Markdown en blocs, comme s'il était écrit dans la page (ses liens partent d'elle)."""
        ...


class PageTitles(Protocol):
    """Choisir une page par son titre, l'arborescence : les titres seuls."""

    def page_titles(self, workspace: str) -> list[PageSummary]:
        """Toutes les pages du workspace, chaque page avant ses enfants : leur titre, lu dans chaque fichier."""
        ...


class PageFolders(Protocol):
    """Retrouver des pages par la forme de l'arborescence, sans lire ni compter toutes les pages."""

    def pages_with_folder(self, workspace: str, folder: str) -> list[PageId]:
        """Les pages qui ont une sous-page de ce nom, elle-même dotée de sous-pages (un dossier de ce nom)."""
        ...


class PageLinks(Protocol):
    """Les pages qui pointent ici, l'ordre des sous-pages : l'index des liens du workspace."""

    def links_of(self, workspace: str) -> Mapping[PageId, tuple[PageId, ...]]:
        """Les pages liées par chaque page du workspace, dans l'ordre de leur premier lien."""
        ...

    def linking_to(self, workspace: str, page_id: PageId) -> list[PageSummary]:
        """Les pages qui ont un lien vers cette page (elle-même exceptée), par titre."""
        ...


class PageTexts(Protocol):
    """La recherche : l'index du texte du workspace."""

    def page_texts(self, workspace: str) -> list[PageText]:
        """Le titre et le texte de chaque page du workspace, chaque page avant ses enfants."""
        ...


class Indexes(Protocol):
    """Les index de chaque workspace : préparés d'avance, gardés d'un lancement à l'autre."""

    def prepare(self, workspace: str) -> None:
        """Les index du workspace à jour, lus d'avance (rien à faire pour un stockage sans lancement)."""
        ...

    def save_indexes(self) -> None:
        """Garde les index pour le prochain lancement (rien à faire pour un stockage sans lancement)."""
        ...


class Attachments(Protocol):
    """Les pièces jointes d'une page."""

    def save_attachment(self, workspace: str, page_id: PageId, name: str, content: BinaryIO, max_bytes: int) -> str:
        """Range un fichier joint avec la page ; un nom déjà pris reçoit un numéro (« rapport 1.pdf »).
        Rend son chemin depuis la racine du workspace ; AttachmentTooLarge au-delà de max_bytes."""
        ...

    def attachment_markdown(self, source: PageId, path: str, text: str) -> str:
        """Le lien Markdown vers un fichier joint, écrit depuis la page source."""
        ...

    def attachment_exists(self, workspace: str, path: str) -> bool: ...

    def attachment_file(self, workspace: str, path: str) -> Any:
        """Le fichier joint à envoyer au navigateur ; AttachmentNotFound s'il n'existe pas."""
        ...

    def discard_attachment(self, workspace: str, path: str) -> None: ...


class Links(Protocol):
    """Les liens entre pages, écrits dans le format du stockage."""

    def link_markdown(self, source: PageId, target: PageId, text: str) -> str:
        """Le Markdown d'un lien vers target, écrit dans la page source."""
        ...

    def fix_links(self, workspace: str, source: PageId, markdown: str) -> LinkFix:
        """Corrige les liens d'un Markdown destiné à la page source, écrits avec le chemin d'une page du workspace
        au lieu du chemin relatif ; signale ceux qui mènent à des pages absentes."""
        ...


class Moves(Protocol):
    """Ranger une page sous une autre."""

    def move_page(self, workspace: str, page_id: PageId, new_parent: PageId) -> PageId:
        """Range la page (sous-pages et pièces jointes comprises) sous new_parent ; les liens du workspace qui la
        concernent sont récrits. AlreadyExists si le nom est pris ; CannotMovePage si c'est impossible."""
        ...


class Trash(Protocol):
    """La corbeille d'un workspace."""

    def trash_page(self, workspace: str, page_id: PageId) -> TrashEntry:
        """Envoie la page et ses pages enfants dans la corbeille du workspace."""
        ...

    def list_trash(self, workspace: str) -> list[TrashEntry]: ...

    def purge_trash(self, workspace: str, entry_id: str) -> None:
        """Supprime pour de bon une entrée de la corbeille ; TrashEntryNotFound si elle n'y est pas."""
        ...

    def restore_page(self, workspace: str, entry_id: str, parent_id: PageId) -> PageId:
        """Range la page (et ses enfants) sous parent_id ; AlreadyExists si le nom y est pris."""
        ...


class Intents(Protocol):
    """Le journal des gestes en cours d'un workspace : un geste qui écrit plusieurs fichiers y est noté avant d'écrire,
    effacé une fois fini ; un geste interrompu (arrêt du wiki) s'y retrouve, pour être terminé au lancement suivant."""

    def note_intent(self, workspace: str, intent: Mapping[str, str]) -> str:
        """Note le geste ; rend de quoi l'effacer."""
        ...

    def pending_intents(self, workspace: str) -> list[tuple[str, dict[str, str]]]:
        """Les gestes notés et pas encore effacés, dans l'ordre où ils l'ont été."""
        ...

    def clear_intent(self, workspace: str, intent_id: str) -> None: ...


class TypedPages(Protocol):
    """Les pages d'un type (Kanban, carte mentale…), lues et écrites dans le format de leur type (page_type : la valeur
    de leur propriété « type », par exemple KANBAN_TYPE)."""

    def typed_of(self, page_type: str, markdown: str) -> Any:
        """Ce Markdown (le corps d'une page) lu dans le format de ce type."""
        ...

    def typed_text(self, page_type: str, content: Any) -> str:
        """Le corps d'une page qui a ce contenu (l'inverse de typed_of) : une page créée avec lui l'a dès sa naissance."""
        ...

    def read_typed(self, workspace: str, page_id: PageId, page_type: str) -> tuple[Any, str]:
        """Le contenu de la page dans le format de son type, et sa version."""
        ...

    def write_typed(self, workspace: str, page_id: PageId, page_type: str, content: Any, expected_version: str) -> str:
        """Enregistre le contenu (le reste de l'en-tête est gardé) ; VersionConflict si la page a changé. Rend la
        nouvelle version."""
        ...


class WorkspaceRepository(Workspaces, PageStore, PageTitles, PageFolders, PageLinks, PageTexts, Indexes, Attachments, Links, Moves, Trash, TypedPages, Intents, Protocol):
    """Le stockage complet, fait de ses rôles ; un cas d'usage n'en appelle que quelques-uns."""


class Extractor(Protocol):
    """Le contenu principal d'une page web (sans menus ni publicités), en Markdown."""

    def extract(self, content: bytes, url: str) -> str: ...


class Browser(Protocol):
    """Affiche une page comme un navigateur (JavaScript exécuté) ; rend son HTML. FetchError si impossible."""

    def render(self, url: str) -> bytes: ...

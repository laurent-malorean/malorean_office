"""Cas d'usage : importer une page depuis une adresse. Un PDF (joint, transcrit en arrière-plan) ou une page web (son
contenu principal) ; quand le wiki ne peut pas récupérer le contenu, une IA donne son texte (transcript)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from wiki.application.ports import (
    AlreadyExists,
    Background,
    Browser,
    Download,
    Extractor,
    Fetcher,
    FetchError,
    ForbiddenAddress,
    InvalidAddress,
    PageNotFound,
    Transcriber,
    VersionConflict,
    WorkspaceRepository,
)
from wiki.application.writing import CreateChildPage
from wiki.domain.model import (
    PageId,
    PageSource,
    PageSummary,
    attachment_name,
    clean_title,
    page_name,
)

TRANSCRIPT_PENDING = "_Transcription en cours…_"


TRANSCRIPT_EMPTY = "_Aucun texte trouvé dans ce PDF (PDF scanné ? pas de reconnaissance de caractères)._"


_PDF_SIGNATURE = b"%PDF-"


class NotAPdf(ValueError):
    pass


# Origine du texte d'une page importée : le wiki l'a récupéré lui-même, ou une IA l'a fourni (souvent incomplet).
TRANSCRIPT_PROPERTY = "transcript"


TRANSCRIPT_BY_WIKI = "wiki"


TRANSCRIPT_BY_AI = "ia"


def is_pdf(download: Download) -> bool:
    """Reconnu à sa signature, pas au type annoncé par le site."""
    signature = download.content.read(len(_PDF_SIGNATURE))
    download.content.seek(0)
    return signature == _PDF_SIGNATURE


def _check_new_page(repository: WorkspaceRepository, workspace: str, parent_id: PageId, title: str, version: str) -> str:
    """Avant tout téléchargement : un titre déjà pris ou une page changée entre-temps ne coûtent rien."""
    title = clean_title(title)
    if repository.get_page(workspace, parent_id).version != version:
        raise VersionConflict(str(parent_id))
    if repository.page_exists(workspace, parent_id.child(page_name(title))):
        raise AlreadyExists(page_name(title))
    return title


class ImportPdf:
    """Crée une page enfant « source, Raw, Transcript » à partir de l'adresse d'un PDF : la source dans les
    propriétés, le PDF joint sous « Raw », sa transcription en Markdown sous « Transcript ». La page est
    créée tout de suite ; la transcription, longue sur un petit ordinateur, se fait en arrière-plan."""

    def __init__(
        self,
        repository: WorkspaceRepository,
        fetcher: Fetcher,
        transcriber: Transcriber,
        background: Background,
        max_bytes: int,
    ) -> None:
        self._repository = repository
        self._fetcher = fetcher
        self._transcriber = transcriber
        self._background = background
        self._max_bytes = max_bytes
        self._create = CreateChildPage(repository)

    def __call__(
        self, workspace: str, parent_id: PageId, url: str, title: str, position: int, version: str
    ) -> PageSummary:
        title = _check_new_page(self._repository, workspace, parent_id, title, version)
        with self._fetcher.fetch(url, self._max_bytes) as download:
            if not is_pdf(download):
                raise NotAPdf("seulement les PDF pour l'instant")
            return self.from_download(workspace, parent_id, url, title, position, version, download)

    def from_download(
        self, workspace: str, parent_id: PageId, url: str, title: str, position: int, version: str, download: Download
    ) -> PageSummary:
        """Le PDF déjà téléchargé (titre et version déjà vérifiés)."""
        name = attachment_name(_pdf_name(download.filename))
        child_id = parent_id.child(page_name(title))
        raw = self._repository.attachment_markdown(child_id, f"{child_id}/{name}", name)
        child = self._create(
            workspace, parent_id, title, position, version,
            f"## Raw\n\n{raw}\n\n## Transcript\n\n{TRANSCRIPT_PENDING}",
            {"source": url, TRANSCRIPT_PROPERTY: TRANSCRIPT_BY_WIKI},
        )
        path = self._repository.save_attachment(workspace, child.id, name, download.content, self._max_bytes)
        self._background.run(lambda: self._transcribe(workspace, child.id, path))
        return child

    def _transcribe(self, workspace: str, page_id: PageId, path: str) -> None:
        try:
            text = self._transcriber.transcribe(self._repository.attachment_file(workspace, path)).strip()
        except Exception as error:  # noqa: BLE001 — l'échec est écrit dans la page, pour la personne
            text = f"Échec de la transcription : {error}"
        _replace_pending(self._repository, workspace, page_id, text or TRANSCRIPT_EMPTY)


def _replace_pending(repository: WorkspaceRepository, workspace: str, page_id: PageId, text: str) -> None:
    """Remplace le message d'attente ; la page a pu être modifiée entre-temps (on réessaie), ou supprimée."""
    for _ in range(5):
        try:
            source = repository.read_source(workspace, page_id)
        except PageNotFound:
            return
        if TRANSCRIPT_PENDING not in source.markdown:
            return
        try:
            repository.write_source(
                workspace, page_id, source.markdown.replace(TRANSCRIPT_PENDING, text, 1), source.version
            )
            return
        except VersionConflict:
            continue


def _pdf_name(filename: str) -> str:
    return filename if filename.lower().endswith(".pdf") else f"{filename}.pdf"


class ImportPdfAtEnd:
    """Pour une IA : la page se crée à la fin de la page indiquée (la page principale à défaut),
    sur sa version du moment."""

    def __init__(self, import_pdf: ImportPdf, repository: WorkspaceRepository) -> None:
        self._import = import_pdf
        self._repository = repository

    def __call__(self, workspace: str, url: str, title: str, parent_id: PageId | None = None) -> PageSummary:
        parent_id = parent_id or self._repository.get_workspace(workspace).main_page
        parent = self._repository.get_page(workspace, parent_id)
        return self._import(workspace, parent_id, url, title, len(parent.block_sources), parent.version)


class NotAWebPage(ValueError):
    pass


@dataclass(frozen=True)
class ImportResult:
    page: PageSummary
    content_imported: bool
    # Pourquoi le contenu n'a pas été récupéré (None s'il l'a été).
    reason: str | None = None
    # PDF : la transcription se fait en arrière-plan, quelques instants plus tard.
    pending: bool = False


_TEXT_TYPES = {"text/plain", "text/markdown", "text/x-markdown"}


_HTML_TYPES = {"text/html", "application/xhtml+xml", ""}


class ImportPage:
    """Crée une page enfant à partir d'une adresse, avec sa source en propriété. Le contenu principal de la page
    (sans menus ni publicités) va sous « Transcript » quand le wiki peut le récupérer ; sinon, la page est créée
    quand même et la réponse dit pourquoi (une IA peut alors fournir son transcript). Un PDF est importé comme tel.
    Avec un navigateur (fonctionnalité facultative), une page sans texte est réessayée en l'affichant : c'est le cas
    des pages construites en JavaScript."""

    def __init__(
        self,
        repository: WorkspaceRepository,
        fetcher: Fetcher,
        extractor: Extractor,
        import_pdf: ImportPdf,
        max_bytes: int,
        browser: Browser | None = None,
    ) -> None:
        self._repository = repository
        self._fetcher = fetcher
        self._extractor = extractor
        self._import_pdf = import_pdf
        self._max_bytes = max_bytes
        self._browser = browser
        self._create = CreateChildPage(repository)

    def __call__(
        self, workspace: str, parent_id: PageId, url: str, title: str, position: int, version: str
    ) -> ImportResult:
        title = _check_new_page(self._repository, workspace, parent_id, title, version)
        try:
            download = self._fetcher.fetch(url, self._max_bytes)
        except (InvalidAddress, ForbiddenAddress):
            raise  # adresse refusée : rien n'est créé
        except FetchError as error:
            return self._without_content(workspace, parent_id, url, title, position, version, _reason(error))
        with download:
            if is_pdf(download):
                page = self._import_pdf.from_download(workspace, parent_id, url, title, position, version, download)
                return ImportResult(page, True, pending=True)
            if download.content_type in _TEXT_TYPES:
                markdown = download.content.read().decode("utf-8", errors="replace").strip()
            elif download.content_type in _HTML_TYPES:
                markdown = self._extractor.extract(download.content.read(), url).strip()
            else:
                raise NotAWebPage(f"ce n'est pas une page web ({download.content_type})")
        reason = "page construite en JavaScript, ou sans texte : son contenu n'est pas dans ce qu'envoie le site"
        if not markdown and self._browser is not None and download.content_type in _HTML_TYPES:
            try:
                markdown = self._extractor.extract(self._browser.render(url), url).strip()
            except FetchError as error:
                reason = f"page construite en JavaScript, et le navigateur n'a pas pu l'afficher ({error})"
        if not markdown:
            return self._without_content(workspace, parent_id, url, title, position, version, reason)
        page = self._create(
            workspace, parent_id, title, position, version,
            f"## Transcript\n\n{markdown}", {"source": url, TRANSCRIPT_PROPERTY: TRANSCRIPT_BY_WIKI},
        )
        return ImportResult(page, True)

    def _without_content(
        self, workspace: str, parent_id: PageId, url: str, title: str, position: int, version: str, reason: str
    ) -> ImportResult:
        page = self._create(
            workspace, parent_id, title, position, version,
            f"## Transcript\n\n_Contenu non récupéré : {reason}._", {"source": url},
        )
        return ImportResult(page, False, reason)


def _reason(error: FetchError) -> str:
    match error.status:
        case None:
            return f"site injoignable ({error})"
        case 401 | 407:
            return "connexion requise : la page n'est accessible qu'avec un compte"
        case 403 | 429 | 503:
            return f"le site refuse les robots, ou demande un compte (réponse {error.status})"
        case 404 | 410:
            return f"page introuvable (réponse {error.status})"
        case status:
            return f"le site répond {status}"


class ImportPageAtEnd:
    """Pour une IA : la page se crée à la fin de la page indiquée (la page principale à défaut)."""

    def __init__(self, import_page: ImportPage, repository: WorkspaceRepository) -> None:
        self._import = import_page
        self._repository = repository

    def __call__(self, workspace: str, url: str, title: str, parent_id: PageId | None = None) -> ImportResult:
        parent_id = parent_id or self._repository.get_workspace(workspace).main_page
        parent = self._repository.get_page(workspace, parent_id)
        return self._import(workspace, parent_id, url, title, len(parent.block_sources), parent.version)


_TRANSCRIPT_HEADING = re.compile(r"^##\s+Transcript\s*$")


_LEVEL_2_HEADING = re.compile(r"^##(?!#)\s")


class SetTranscript:
    """Pour une IA qui a lu la page elle-même : son texte remplace la section « Transcript » (ajoutée à la fin si
    la page n'en a pas), et la page indique que le transcript vient d'une IA."""

    def __init__(self, repository: WorkspaceRepository) -> None:
        self._repository = repository

    def __call__(self, workspace: str, page_id: PageId, markdown: str) -> PageSource:
        for _ in range(5):  # la page a pu changer entre la lecture et l'écriture
            source = self._repository.read_source(workspace, page_id)
            try:
                written = self._repository.write_source(
                    workspace, page_id, _with_transcript(source.markdown, markdown.strip()), source.version
                )
                break
            except VersionConflict:
                continue
        else:
            raise VersionConflict(str(page_id))
        return self._repository.write_property(
            workspace, page_id, TRANSCRIPT_PROPERTY, TRANSCRIPT_BY_AI, written.version
        )


def _with_transcript(markdown: str, transcript: str) -> str:
    lines = markdown.strip("\n").split("\n") if markdown.strip() else []
    start = next((i for i, line in enumerate(lines) if _TRANSCRIPT_HEADING.match(line)), None)
    if start is None:
        return "\n\n".join(part for part in (markdown.strip("\n"), f"## Transcript\n\n{transcript}") if part)
    end = next((i for i in range(start + 1, len(lines)) if _LEVEL_2_HEADING.match(lines[i])), len(lines))
    after = "\n".join(lines[end:])
    before = "\n".join(lines[:start])
    section = f"## Transcript\n\n{transcript}"
    return "\n\n".join(part for part in (before.strip("\n"), section, after.strip("\n")) if part)

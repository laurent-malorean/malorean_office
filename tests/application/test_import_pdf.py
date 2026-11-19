"""Importer un PDF depuis son adresse : une page « source, Raw, Transcript », transcrite en arrière-plan."""

import io

import pytest

from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.ports import AlreadyExists, Download, FetchError, VersionConflict
from wiki.application.imports import TRANSCRIPT_EMPTY, TRANSCRIPT_PENDING, ImportPdf, ImportPdfAtEnd, NotAPdf
from wiki.application.reading import OpenPage
from wiki.domain.model import PageId, Property

URL = "https://exemple.org/docs/rapport.pdf"
PDF = b"%PDF-1.7 contenu"


class Fetcher:
    def __init__(self, content=PDF, content_type="application/pdf", filename="rapport.pdf"):
        self.content, self.content_type, self.filename = content, content_type, filename
        self.calls = 0

    def fetch(self, url, max_bytes):
        self.calls += 1
        return Download(io.BytesIO(self.content), self.content_type, self.filename)


class Transcriber:
    def __init__(self, text="### Titre\n\nLe texte du PDF.", error=None):
        self.text, self.error = text, error

    def transcribe(self, path):
        if self.error:
            raise self.error
        return self.text


class Later:
    """Arrière-plan : les tâches attendent qu'on les lance."""

    def __init__(self):
        self.tasks = []

    def run(self, task):
        self.tasks.append(task)

    def finish(self):
        while self.tasks:
            self.tasks.pop(0)()


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.set_chunks("doc", "accueil", ("a", "b"))
    return repo


def importer(repo, fetcher=None, transcriber=None, later=None):
    return ImportPdf(repo, fetcher or Fetcher(), transcriber or Transcriber(), later or Later(), max_bytes=1000)


def version(repo):
    return OpenPage(repo)("doc", PageId.parse("accueil")).page.version


def source(repo, page="accueil/rapport-2026"):
    return repo.read_source("doc", PageId.parse(page)).markdown


def test_the_page_is_created_at_once_with_its_source_and_the_raw_pdf(repo):
    later = Later()

    page = importer(repo, later=later)("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))

    assert page.title == "Rapport 2026"
    opened = OpenPage(repo)("doc", page.id).page
    assert opened.properties == (Property("source", URL), Property("transcript", "wiki"))
    assert source(repo) == f"## Raw\n\n[rapport.pdf](accueil/rapport-2026/rapport.pdf)\n\n## Transcript\n\n{TRANSCRIPT_PENDING}"
    assert repo.attachment_file("doc", "accueil/rapport-2026/rapport.pdf") == PDF
    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.block_sources[1] == "[Rapport 2026](accueil/rapport-2026)"
    assert len(later.tasks) == 1


def test_the_transcript_replaces_the_waiting_message(repo):
    later = Later()
    importer(repo, later=later)("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))

    later.finish()

    assert source(repo).endswith("## Transcript\n\n### Titre\n\nLe texte du PDF.")


def test_a_pdf_without_text_says_so(repo):
    later = Later()
    importer(repo, transcriber=Transcriber(text="  \n"), later=later)("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))

    later.finish()

    assert source(repo).endswith(TRANSCRIPT_EMPTY)


def test_a_failed_transcription_says_so(repo):
    later = Later()
    importer(repo, transcriber=Transcriber(error=RuntimeError("fichier abîmé")), later=later)(
        "doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo)
    )

    later.finish()

    assert source(repo).endswith("Échec de la transcription : fichier abîmé")


def test_the_transcript_waits_for_a_page_edited_meanwhile(repo):
    later = Later()
    page = importer(repo, later=later)("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))
    edited = source(repo).replace("## Raw", "Une note.\n\n## Raw")
    repo.write_source("doc", page.id, edited, repo.read_source("doc", page.id).version)

    later.finish()

    assert source(repo).startswith("Une note.") and source(repo).endswith("Le texte du PDF.")


def test_a_page_deleted_before_its_transcript_is_left_alone(repo):
    later = Later()
    page = importer(repo, later=later)("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))
    repo.discard_page("doc", page.id)

    later.finish()  # pas d'erreur


def test_only_pdf_documents_are_accepted(repo):
    fetcher = Fetcher(content=b"<html>une page</html>", content_type="text/html", filename="index.html")

    with pytest.raises(NotAPdf):
        importer(repo, fetcher)("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))
    assert not repo.page_exists("doc", PageId.parse("accueil/rapport-2026"))


def test_a_pdf_is_recognised_by_its_content_whatever_the_site_says(repo):
    fetcher = Fetcher(content_type="application/octet-stream", filename="telecharger")

    importer(repo, fetcher)("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))

    assert "[telecharger.pdf](accueil/rapport-2026/telecharger.pdf)" in source(repo)


def test_title_and_version_are_checked_before_downloading(repo):
    repo.add_page("doc", "accueil/rapport-2026", "Rapport 2026")
    fetcher = Fetcher()

    with pytest.raises(AlreadyExists):
        importer(repo, fetcher)("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))
    with pytest.raises(VersionConflict):
        importer(repo, fetcher)("doc", PageId.parse("accueil"), URL, "Autre", 1, "perimee")
    assert fetcher.calls == 0


def test_a_download_error_creates_nothing(repo):
    class Failing:
        def fetch(self, url, max_bytes):
            raise FetchError("site introuvable")

    with pytest.raises(FetchError):
        importer(repo, Failing())("doc", PageId.parse("accueil"), URL, "Rapport 2026", 1, version(repo))
    assert not repo.page_exists("doc", PageId.parse("accueil/rapport-2026"))


def test_for_an_ai_the_page_goes_at_the_end_of_the_given_page_or_of_the_main_page(repo):
    later = Later()
    at_end = ImportPdfAtEnd(importer(repo, later=later), repo)

    page = at_end("doc", URL, "Rapport 2026")

    assert page.id == PageId.parse("accueil/rapport-2026")
    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.block_sources[-1] == "[Rapport 2026](accueil/rapport-2026)"

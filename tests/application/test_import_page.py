"""Importer une page web : la page est créée avec sa source ; son contenu y est mis si le wiki peut le récupérer,
sinon la réponse dit pourquoi, et l'IA peut fournir son propre transcript."""

import io

import pytest

from tests.application.test_import_pdf import Later, Transcriber
from tests.fakes import InMemoryWorkspaceRepository
from wiki.application.ports import AlreadyExists, Download, FetchError, ForbiddenAddress, InvalidAddress, VersionConflict
from wiki.application.imports import ImportPage, ImportPageAtEnd, ImportPdf, NotAWebPage, SetTranscript
from wiki.application.reading import OpenPage
from wiki.domain.model import PageId, Property

URL = "https://exemple.org/ddd"


class Fetcher:
    def __init__(self, content=b"<html>article</html>", content_type="text/html", error=None):
        self.content, self.content_type, self.error = content, content_type, error
        self.calls = 0

    def fetch(self, url, max_bytes):
        self.calls += 1
        if self.error:
            raise self.error
        return Download(io.BytesIO(self.content), self.content_type, "ddd")


class Extractor:
    def __init__(self, text="### Le DDD\n\nLe métier au centre."):
        self.text = text

    def extract(self, content, url):
        return self.text


class ContentByPage:
    """Extracteur qui reconnaît la page affichée par le navigateur."""

    def extract(self, content, url):
        return "Le contenu affiché par le navigateur." if content == b"<html>rendue</html>" else ""


class Browser:
    def __init__(self, html=b"<html>rendue</html>", error=None):
        self.html, self.error = html, error
        self.calls = []

    def render(self, url):
        self.calls.append(url)
        if self.error:
            raise self.error
        return self.html


@pytest.fixture
def repo():
    repo = InMemoryWorkspaceRepository()
    repo.add_page("doc", "accueil", "Accueil")
    repo.set_chunks("doc", "accueil", ("a",))
    return repo


def importer(repo, fetcher=None, extractor=None, later=None, browser=None):
    pdf = ImportPdf(repo, fetcher or Fetcher(), Transcriber(), later or Later(), max_bytes=1000)
    return ImportPage(repo, fetcher or Fetcher(), extractor or Extractor(), pdf, max_bytes=1000, browser=browser)


def version(repo):
    return OpenPage(repo)("doc", PageId.parse("accueil")).page.version


def run(repo, **kwargs):
    return importer(repo, **kwargs)("doc", PageId.parse("accueil"), URL, "DDD vite fait", 1, version(repo))


def page(repo):
    return OpenPage(repo)("doc", PageId.parse("accueil/ddd-vite-fait")).page


def source(repo):
    # (Le stockage de test marque un changement de propriété par une espace en fin de texte.)
    return repo.read_source("doc", PageId.parse("accueil/ddd-vite-fait")).markdown.rstrip()


def test_a_web_page_is_imported_with_its_content(repo):
    result = run(repo)

    assert result.content_imported and result.reason is None
    assert result.page.title == "DDD vite fait"
    assert page(repo).properties == (Property("source", URL), Property("transcript", "wiki"))
    assert source(repo) == "## Transcript\n\n### Le DDD\n\nLe métier au centre."
    assert OpenPage(repo)("doc", PageId.parse("accueil")).page.block_sources[1] == "[DDD vite fait](accueil/ddd-vite-fait)"


def test_plain_text_is_kept_as_it_is(repo):
    run(repo, fetcher=Fetcher(content="# Notes\n\nDu texte brut.".encode(), content_type="text/markdown"))

    assert source(repo) == "## Transcript\n\n# Notes\n\nDu texte brut."


def test_a_page_built_in_javascript_creates_the_page_and_says_why(repo):
    result = run(repo, extractor=Extractor(text="  "))

    assert not result.content_imported
    assert "JavaScript" in result.reason
    assert page(repo).properties == (Property("source", URL),)
    assert source(repo).startswith("## Transcript\n\n_Contenu non récupéré : ")


# --- Avec le navigateur (fonctionnalité activée) : seulement quand la page n'a pas de texte sans lui ---


def test_a_page_built_in_javascript_is_imported_through_the_browser(repo):
    browser = Browser()

    result = run(repo, extractor=ContentByPage(), browser=browser)

    assert result.content_imported and result.reason is None
    assert browser.calls == [URL]
    assert source(repo) == "## Transcript\n\nLe contenu affiché par le navigateur."
    assert page(repo).properties == (Property("source", URL), Property("transcript", "wiki"))


def test_the_browser_is_not_used_when_the_page_already_has_its_text(repo):
    browser = Browser()

    run(repo, browser=browser)

    assert browser.calls == []
    assert source(repo) == "## Transcript\n\n### Le DDD\n\nLe métier au centre."


def test_a_page_still_empty_in_the_browser_creates_the_page_and_says_why(repo):
    result = run(repo, extractor=Extractor(text=""), browser=Browser())

    assert not result.content_imported
    assert "JavaScript" in result.reason


def test_a_browser_failure_creates_the_page_and_says_why(repo):
    result = run(repo, extractor=ContentByPage(), browser=Browser(error=FetchError("délai dépassé")))

    assert not result.content_imported
    assert "navigateur" in result.reason
    assert page(repo).properties == (Property("source", URL),)


def test_the_browser_is_not_used_when_the_site_refuses_the_page(repo):
    browser = Browser()

    run(repo, fetcher=Fetcher(error=FetchError("le site répond 403", 403)), browser=browser)

    assert browser.calls == []


@pytest.mark.parametrize(
    ("error", "words"),
    [
        (FetchError("le site répond 401", 401), "connexion requise"),
        (FetchError("le site répond 403", 403), "refuse"),
        (FetchError("le site répond 429", 429), "refuse"),
        (FetchError("le site répond 404", 404), "introuvable"),
        (FetchError("délai dépassé"), "injoignable"),
    ],
)
def test_a_page_the_site_does_not_give_is_created_and_the_reason_given(repo, error, words):
    result = run(repo, fetcher=Fetcher(error=error))

    assert not result.content_imported
    assert words in result.reason
    assert page(repo).properties == (Property("source", URL),)


@pytest.mark.parametrize("error", [ForbiddenAddress("adresse du réseau local refusée"), InvalidAddress("adresse invalide")])
def test_a_refused_address_creates_nothing(repo, error):
    with pytest.raises(FetchError):
        run(repo, fetcher=Fetcher(error=error))
    assert not repo.page_exists("doc", PageId.parse("accueil/ddd-vite-fait"))


def test_something_that_is_not_a_page_creates_nothing(repo):
    with pytest.raises(NotAWebPage):
        run(repo, fetcher=Fetcher(content=b"\x89PNG", content_type="image/png"))
    assert not repo.page_exists("doc", PageId.parse("accueil/ddd-vite-fait"))


def test_a_pdf_address_is_imported_as_a_pdf(repo):
    later = Later()

    result = run(repo, fetcher=Fetcher(content=b"%PDF-1.7", content_type="application/pdf"), later=later)

    assert result.content_imported and result.pending
    assert source(repo).startswith("## Raw\n\n")
    assert page(repo).properties == (Property("source", URL), Property("transcript", "wiki"))
    later.finish()
    assert source(repo).endswith("Le texte du PDF.")


def test_title_and_version_are_checked_before_downloading(repo):
    repo.add_page("doc", "accueil/ddd-vite-fait", "DDD vite fait")
    fetcher = Fetcher()

    with pytest.raises(AlreadyExists):
        run(repo, fetcher=fetcher)
    with pytest.raises(VersionConflict):
        importer(repo, fetcher=fetcher)("doc", PageId.parse("accueil"), URL, "Autre", 1, "perimee")
    assert fetcher.calls == 0


def test_for_an_ai_the_page_goes_at_the_end_of_the_given_page(repo):
    result = ImportPageAtEnd(importer(repo), repo)("doc", URL, "DDD vite fait")

    assert result.page.id == PageId.parse("accueil/ddd-vite-fait")


# --- Transcript fourni par l'IA, quand le wiki n'a pas pu récupérer la page ---


def test_the_ai_transcript_replaces_the_transcript_section_and_is_marked_as_such(repo):
    run(repo, extractor=Extractor(text=""))
    note = "Une note.\n\n"
    repo.write_source("doc", PageId.parse("accueil/ddd-vite-fait"), note + source(repo) + "\n\n## Notes\n\nÀ relire.", repo.read_source("doc", PageId.parse("accueil/ddd-vite-fait")).version)

    SetTranscript(repo)("doc", PageId.parse("accueil/ddd-vite-fait"), "Résumé fait par l'IA.")

    assert source(repo) == "Une note.\n\n## Transcript\n\nRésumé fait par l'IA.\n\n## Notes\n\nÀ relire."
    assert page(repo).properties == (Property("source", URL), Property("transcript", "ia"))


def test_the_ai_transcript_is_added_when_the_page_has_none(repo):
    repo.add_page("doc", "accueil/ddd-vite-fait", "DDD vite fait")
    repo.write_source("doc", PageId.parse("accueil/ddd-vite-fait"), "Intro.", repo.read_source("doc", PageId.parse("accueil/ddd-vite-fait")).version)

    SetTranscript(repo)("doc", PageId.parse("accueil/ddd-vite-fait"), "Le texte.")

    assert source(repo) == "Intro.\n\n## Transcript\n\nLe texte."

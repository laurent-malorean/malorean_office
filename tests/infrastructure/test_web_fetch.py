"""Téléchargement d'une adresse : seulement des adresses publiques, taille et redirections limitées."""

import http.server
import socket
import threading

import pytest

from wiki.application.ports import AttachmentTooLarge, FetchError, ForbiddenAddress, InvalidAddress
from wiki.infrastructure.web_fetch import HttpFetcher, is_public


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.1.2.3", "192.168.1.252", "172.16.0.1", "169.254.1.1", "100.100.1.1", "0.0.0.0",
     "::1", "fe80::1", "fd00::1", "::ffff:192.168.1.1"],
)
def test_local_network_addresses_are_not_public(address):
    assert not is_public(address)


@pytest.mark.parametrize("address", ["93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"])
def test_internet_addresses_are_public(address):
    assert is_public(address)


def test_a_name_that_leads_to_the_local_network_is_refused():
    fetcher = HttpFetcher(resolve=lambda host, port: ["192.168.1.1"])

    with pytest.raises(ForbiddenAddress):
        fetcher.fetch("https://box.exemple.org/admin", max_bytes=100)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://exemple.org/a.pdf", "pas une adresse", "http://"])
def test_only_web_addresses_are_fetched(url):
    with pytest.raises(InvalidAddress):
        HttpFetcher().fetch(url, max_bytes=100)


# --- Contre un petit serveur local (le contrôle des adresses est levé pour ces tests) ---


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        routes = {
            "/doc.pdf": (200, {"Content-Type": "application/pdf"}, b"%PDF-1.7 bonjour"),
            "/telecharger": (200, {"Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="Rapport annuel.pdf"'}, b"%PDF"),
            "/ailleurs": (302, {"Location": "/doc.pdf"}, b""),
            "/boucle": (302, {"Location": "/boucle"}, b""),
            "/vers-interne": (302, {"Location": "http://interne.test/secret.pdf"}, b""),
            "/gros.pdf": (200, {"Content-Type": "application/pdf"}, b"x" * 2000),
            "/prive": (401, {}, b""),
            "/interdit": (403, {}, b""),
        }
        status, headers, body = routes.get(self.path, (404, {}, b""))
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture
def fetcher():
    return HttpFetcher(allow=lambda address: True)


def test_download_with_its_type_and_name(site, fetcher):
    with fetcher.fetch(f"{site}/doc.pdf", max_bytes=1000) as download:
        assert download.content.read() == b"%PDF-1.7 bonjour"
        assert download.content_type == "application/pdf"
        assert download.filename == "doc.pdf"


def test_the_name_given_by_the_site_wins(site, fetcher):
    with fetcher.fetch(f"{site}/telecharger", max_bytes=1000) as download:
        assert download.filename == "Rapport annuel.pdf"


def test_redirections_are_followed_but_not_forever(site, fetcher):
    with fetcher.fetch(f"{site}/ailleurs", max_bytes=1000) as download:
        assert download.content.read().startswith(b"%PDF")
    with pytest.raises(FetchError):
        fetcher.fetch(f"{site}/boucle", max_bytes=1000)


def test_a_redirection_to_the_local_network_is_refused(site):
    # Le site est autorisé, pas l'adresse interne vers laquelle il renvoie.
    addresses = {"127.0.0.1": "127.0.0.1", "interne.test": "10.0.0.1"}
    fetcher = HttpFetcher(allow=lambda address: address == "127.0.0.1", resolve=lambda host, port: [addresses[host]])

    with pytest.raises(ForbiddenAddress):
        fetcher.fetch(f"{site}/vers-interne", max_bytes=1000)


def test_errors_and_limits(site, fetcher):
    with pytest.raises(FetchError):
        fetcher.fetch(f"{site}/absent", max_bytes=1000)
    with pytest.raises(AttachmentTooLarge):
        fetcher.fetch(f"{site}/gros.pdf", max_bytes=1000)


@pytest.mark.parametrize(("path", "status"), [("/prive", 401), ("/interdit", 403), ("/absent", 404)])
def test_the_status_given_by_the_site_is_kept(site, fetcher, path, status):
    with pytest.raises(FetchError) as error:
        fetcher.fetch(f"{site}{path}", max_bytes=1000)

    assert error.value.status == status


def test_a_site_that_does_not_answer_has_no_status(fetcher):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]

    with pytest.raises(FetchError) as error:
        fetcher.fetch(f"http://127.0.0.1:{port}/", max_bytes=1000)

    assert error.value.status is None

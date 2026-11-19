"""Affichage d'une page dans un navigateur sans écran (Playwright) : le JavaScript s'exécute, mais rien de ce que
charge la page ne peut atteindre le réseau local."""

import http.server
import socket
import threading

import pytest

from wiki.application.ports import FetchError, ForbiddenAddress
from wiki.infrastructure.web_browser import BrowserRenderer

pytestmark = pytest.mark.navigateur

SECRET = "SECRET-DU-RESEAU-LOCAL"


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        port = self.server.server_address[1]
        script = {
            "/js": "document.body.innerHTML = '<p>Écrit par le JavaScript.</p>'",
            "/espion": f"fetch('http://localhost:{port}/secret').then(r => r.text())"
                       ".then(t => document.body.innerHTML = '<p>' + t + '</p>')",
        }
        if self.path in script:
            self._send(200, "text/html", f"<html><body></body><script>{script[self.path]}</script></html>")
        elif self.path == "/secret":
            self._send(200, "text/plain", SECRET)
        elif self.path == "/vers-interne":
            self.send_response(302)
            self.send_header("Location", f"http://localhost:{port}/secret")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self._send(404, "text/plain", "")

    def _send(self, status, content_type, text):
        body = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class DualStackServer(http.server.ThreadingHTTPServer):
    """Joignable en 127.0.0.1 comme en ::1 (« localhost » peut désigner l'un ou l'autre)."""

    address_family = socket.AF_INET6

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


@pytest.fixture(scope="module")
def site():
    server = DualStackServer(("::", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


# Pour ces tests : 127.0.0.1 tient lieu d'internet, et « localhost » d'une machine du réseau local.
def resolve(host, port):
    return {"127.0.0.1": ["127.0.0.1"], "localhost": ["192.168.1.10"]}[host]


def renderer(allow=lambda address: address == "127.0.0.1"):
    return BrowserRenderer(allow=allow, resolve=resolve)


def test_the_javascript_of_the_page_is_run(site):
    html = renderer().render(f"{site}/js").decode()

    assert "Écrit par le JavaScript." in html


def test_the_page_cannot_read_the_local_network(site):
    assert SECRET in renderer(allow=lambda address: True).render(f"{site}/espion").decode()  # témoin

    assert SECRET not in renderer().render(f"{site}/espion").decode()


def test_a_redirect_to_the_local_network_is_refused(site):
    with pytest.raises(FetchError):
        renderer().render(f"{site}/vers-interne")


def test_an_address_of_the_local_network_is_refused():
    with pytest.raises(ForbiddenAddress):
        BrowserRenderer().render("http://192.168.1.1/")

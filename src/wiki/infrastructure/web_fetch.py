"""Téléchargement d'un document à partir de son adresse, sans exposer le réseau local.

Le wiki tourne chez soi : sans précaution, une adresse comme http://192.168.1.1/ lui ferait lire la box,
ou http://127.0.0.1:… un service de la machine. On n'accepte donc que http et https vers des adresses
publiques ; chaque redirection est revérifiée ; et on se connecte à l'adresse même qui a été vérifiée
(un nom ne peut pas changer d'adresse entre la vérification et la connexion).
"""

from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import ssl
import tempfile
import time
from collections.abc import Callable
from email.message import Message
from urllib.parse import unquote, urljoin, urlsplit

from wiki.application.ports import AttachmentTooLarge, Download, FetchError, ForbiddenAddress, InvalidAddress

MAX_REDIRECTS = 5
USER_AGENT = "Mozilla/5.0 (compatible; wiki)"


def is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global


def _resolve(host: str, port: int) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]


class HttpFetcher:
    def __init__(
        self,
        *,
        timeout: float = 30,
        deadline: float = 600,
        allow: Callable[[str], bool] = is_public,
        resolve: Callable[[str, int], list[str]] = _resolve,
    ) -> None:
        self._timeout = timeout  # sans nouvelles du site pendant ce délai : abandon
        self._deadline = deadline  # durée totale maximale d'un téléchargement
        self._allow = allow
        self._resolve = resolve

    def fetch(self, url: str, max_bytes: int) -> Download:
        started = time.monotonic()
        for _ in range(MAX_REDIRECTS + 1):
            parts = urlsplit(url)
            if parts.scheme not in ("http", "https") or not parts.hostname:
                raise InvalidAddress("adresse invalide : seules les adresses http et https sont acceptées")
            try:
                port = parts.port or (443 if parts.scheme == "https" else 80)
            except ValueError:
                raise InvalidAddress("adresse invalide") from None
            address = self._checked_address(parts.hostname, port)
            connection_type = _PinnedHTTPS if parts.scheme == "https" else _PinnedHTTP
            connection = connection_type(parts.hostname, port, address, self._timeout)
            try:
                path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
                connection.request("GET", path, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
                response = connection.getresponse()
                if response.status in (301, 302, 303, 307, 308) and response.getheader("Location"):
                    url = urljoin(url, response.getheader("Location"))
                    continue
                if response.status != 200:
                    raise FetchError(f"le site répond « {response.status} {response.reason} »", response.status)
                content = self._save(response, max_bytes, started)
                return Download(content, _content_type(response), _filename(response, parts.path))
            except (OSError, http.client.HTTPException) as error:
                raise FetchError(f"téléchargement impossible : {error}") from None
            finally:
                connection.close()
        raise FetchError("trop de redirections")

    def _checked_address(self, host: str, port: int) -> str:
        try:
            addresses = self._resolve(host, port)
        except OSError:
            raise FetchError(f"site introuvable : {host}") from None
        if not addresses or not all(self._allow(a) for a in addresses):
            raise ForbiddenAddress("adresse du réseau local refusée")
        return addresses[0]

    def _save(self, response: http.client.HTTPResponse, max_bytes: int, started: float):
        declared = response.getheader("Content-Length")
        if declared and declared.isdigit() and int(declared) > max_bytes:
            raise AttachmentTooLarge("document")
        content = tempfile.TemporaryFile()
        try:
            size = 0
            while chunk := response.read(1 << 20):
                size += len(chunk)
                if size > max_bytes:
                    raise AttachmentTooLarge("document")
                if time.monotonic() - started > self._deadline:
                    raise FetchError("téléchargement trop long")
                content.write(chunk)
            content.seek(0)
            return content
        except BaseException:
            content.close()
            raise


class _PinnedHTTP(http.client.HTTPConnection):
    """Connexion à l'adresse vérifiée, quel que soit ce que le nom désignerait entre-temps."""

    def __init__(self, host: str, port: int, address: str, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout)
        self._address = address

    def connect(self) -> None:
        self.sock = socket.create_connection((self._address, self.port), self.timeout)


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._address = address

    def connect(self) -> None:
        sock = socket.create_connection((self._address, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)  # certificat vérifié pour le nom


def _content_type(response: http.client.HTTPResponse) -> str:
    return (response.getheader("Content-Type") or "").split(";")[0].strip().lower()


def _filename(response: http.client.HTTPResponse, path: str) -> str:
    """Le nom donné par le site (Content-Disposition), sinon le dernier morceau de l'adresse."""
    disposition = response.getheader("Content-Disposition")
    if disposition:
        message = Message()
        message["Content-Disposition"] = disposition
        name = message.get_filename()
        if name:
            return name
    name = unquote(path.rstrip("/").rsplit("/", 1)[-1])
    return re.sub(r"\s+", " ", name).strip() or "document"

"""Point d'assemblage : relie l'API au stockage Markdown et aux comptes, et lance le serveur.

Configuration (variables d'environnement, ou fichier .env à la racine du projet) :
    WIKI_WORKSPACES      racine des workspaces (défaut : workspaces/)
    WIKI_ACCOUNTS        fichier des comptes (défaut : _SECRET/comptes.txt)
    WIKI_API_KEYS        fichier des clés d'API, pour les IA (défaut : _SECRET/cles-api.txt)
    WIKI_SECRET_KEY      clé de signature des sessions (créée dans .env au premier lancement)
    WIKI_SECURE_COOKIES  1 : cookie réservé au HTTPS même pour une requête reçue en HTTP (sans lui, seulement en HTTPS)
    WIKI_HOST            adresse d'écoute (défaut : 127.0.0.1)
    WIKI_SSL_CERT, WIKI_SSL_KEY
                         certificat et clé (fichiers .pem) : le wiki répond en HTTPS lui-même, pour l'essayer depuis un
                         téléphone du même réseau (le micro, la dictée, exige du HTTPS) ; ensemble, ou pas du tout
    WIKI_MAX_ATTACHMENT_MB  taille maximale d'une pièce jointe, en Mo (défaut : 200)
    WIKI_PDF_LAYOUT      1 : transcription des PDF avec le modèle de mise en page (meilleurs titres, ~500 Mo
                         de mémoire au plus ; risqué sur un Raspberry Pi 3) ; défaut : mode léger (~200 Mo)
    FORWARDED_ALLOW_IPS  relais dont on croit l'adresse du visiteur (X-Forwarded-For) ; défaut : la machine
                         elle-même (Tailscale Funnel), en IPv4 comme en IPv6
    WIKI_IMPORT_NAVIGATEUR  1 : import des pages web construites en JavaScript avec un navigateur sans écran
                         (~450 à 650 Mo de mémoire le temps d'un import ; trop pour un Raspberry Pi 3) ;
                         défaut : désactivé
"""

from __future__ import annotations

import logging
import os
import re
import secrets
import socket
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from wiki.api.app import create_app
from wiki.infrastructure.accounts import FileAccounts
from wiki.infrastructure.api_keys import FileApiKeys
from wiki.application.imports import ImportPage, ImportPdf
from wiki.infrastructure.background import ThreadBackground
from wiki.infrastructure.git_history import GitHistory
from wiki.infrastructure.page_changes import FilePageChanges
from wiki.infrastructure.pdf_transcript import PdfTranscriber
from wiki.infrastructure.revoked_sessions import FileRevokedSessions
from wiki.infrastructure.web_browser import BrowserRenderer
from wiki.infrastructure.web_extract import WebExtractor
from wiki.infrastructure.web_fetch import HttpFetcher
from wiki.infrastructure.markdown_fs.layout import move_old_workspaces_into_wiki
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

PROJECT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_WORKSPACES_ROOT = PROJECT_DIR / "workspaces"
DEFAULT_ACCOUNTS_FILE = PROJECT_DIR / "_SECRET" / "comptes.txt"
DEFAULT_API_KEYS_FILE = PROJECT_DIR / "_SECRET" / "cles-api.txt"
ENV_FILE = PROJECT_DIR / ".env"
WEB_DIR = PROJECT_DIR / "web"
PORT = 8090


def load_env(path: Path) -> None:
    """Lit les lignes « NOM=valeur » d'un .env ; une variable déjà définie n'est pas remplacée."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        name = name.strip()
        if sep and name and not name.startswith("#"):
            os.environ.setdefault(name, value.strip().strip('"').strip("'"))


def secret_key(env_file: Path) -> str:
    """La clé de signature des sessions ; créée et enregistrée dans le .env si elle manque."""
    load_env(env_file)
    key = os.environ.get("WIKI_SECRET_KEY")
    if not key:
        key = secrets.token_urlsafe(48)
        with env_file.open("a", encoding="utf-8") as env:
            env.write(f"\n# Clé de signature des sessions (la changer déconnecte tout le monde)\nWIKI_SECRET_KEY={key}\n")
        os.chmod(env_file, 0o600)
        os.environ["WIKI_SECRET_KEY"] = key
    return key


def accounts_file() -> Path:
    return Path(os.environ.get("WIKI_ACCOUNTS", DEFAULT_ACCOUNTS_FILE))


def api_keys_file() -> Path:
    return Path(os.environ.get("WIKI_API_KEYS", DEFAULT_API_KEYS_FILE))


def workspaces_dir() -> Path:
    return Path(os.environ.get("WIKI_WORKSPACES", DEFAULT_WORKSPACES_ROOT))


class HideApiKeys(logging.Filter):
    """Masque la clé d'API donnée dans l'adresse du serveur MCP (/api/mcp/<clé>) dans le journal des requêtes."""

    _KEY_IN_PATH = re.compile(r"(/api/mcp/)[^/?\s]+")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                self._KEY_IN_PATH.sub(r"\1•••", arg) if isinstance(arg, str) else arg for arg in record.args
            )
        record.msg = self._KEY_IN_PATH.sub(r"\1•••", str(record.msg))
        return True


class TimestampedOutput(logging.StreamHandler):
    """Sortie du journal du wiki : l'heure, le niveau, le message."""

    def __init__(self) -> None:
        super().__init__()
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))


def timestamped_wiki_log() -> None:
    """Le journal du wiki (connexions refusées, erreurs…) donne l'heure de chaque message."""
    log = logging.getLogger("wiki")
    if not any(isinstance(handler, TimestampedOutput) for handler in log.handlers):
        log.addHandler(TimestampedOutput())
        log.setLevel(logging.INFO)
        log.propagate = False  # la bibliothèque MCP installe un journal général : sinon, chaque message deux fois


def page_browser() -> BrowserRenderer | None:
    """Le navigateur pour importer les pages construites en JavaScript, si le réglage l'active."""
    return BrowserRenderer() if os.environ.get("WIKI_IMPORT_NAVIGATEUR") == "1" else None


def build_app(
    workspaces_root: Path | None = None, accounts_path: Path | None = None, env_file: Path = ENV_FILE
) -> FastAPI:
    key = secret_key(env_file)
    logging.getLogger("uvicorn.access").addFilter(HideApiKeys())
    timestamped_wiki_log()
    root = workspaces_root or workspaces_dir()
    for name in move_old_workspaces_into_wiki(root):
        print(f"Workspace « {name} » rangé dans son dossier wiki/.")
    accounts_path = accounts_path or accounts_file()
    accounts = FileAccounts(accounts_path)
    if not accounts.logins():
        print("Aucun compte : créez-en un avec « uv run wiki-compte ajouter <login> ».")
    # Les index de chaque workspace, dans son dossier (<workspace>/.index/) : hors de son wiki et de son historique.
    repository = FileSystemWorkspaceRepository(root, keep_indexes=True)
    max_attachment_bytes = int(os.environ.get("WIKI_MAX_ATTACHMENT_MB", "200")) * 1024 * 1024
    fetcher = HttpFetcher()
    pdf_import = ImportPdf(
        repository,
        fetcher,
        PdfTranscriber(layout_model=os.environ.get("WIKI_PDF_LAYOUT") == "1"),
        ThreadBackground(),
        max_attachment_bytes,
    )
    page_import = ImportPage(
        repository, fetcher, WebExtractor(), pdf_import, max_attachment_bytes, browser=page_browser()
    )
    return create_app(
        repository,
        web_dir=Path(os.environ.get("WIKI_WEB", WEB_DIR)),
        accounts=accounts,
        api_keys=FileApiKeys(api_keys_file()),
        secret_key=key,
        secure_cookies=os.environ.get("WIKI_SECURE_COOKIES") == "1",
        # À côté des comptes, dans le dossier des secrets.
        revoked_sessions=FileRevokedSessions(accounts_path.parent / "sessions-revoquees.txt"),
        max_attachment_bytes=max_attachment_bytes,
        pdf_import=pdf_import,
        page_import=page_import,
        page_changes=FilePageChanges(root),
        history=GitHistory(root),
    )


def listening_socket(host: str, port: int) -> socket.socket:
    """Socket d'écoute ; « :: » écoute toutes les adresses, en IPv6 et en IPv4 à la fois
    (le serveur web, seul, n'écouterait qu'en IPv6 : Tailscale Funnel, qui passe par 127.0.0.1, échouerait)."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if family == socket.AF_INET6:
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
    sock.bind((host, port))
    return sock


# Le relais local (Tailscale Funnel) donne l'adresse réelle du visiteur dans X-Forwarded-For ;
# sur un socket « :: », il arrive en IPv4 sous la forme « ::ffff:127.0.0.1 ».
LOCAL_PROXIES = "127.0.0.1,::1,::ffff:127.0.0.1"


def server_config(app, host: str) -> uvicorn.Config:
    proxies = os.environ.get("FORWARDED_ALLOW_IPS", LOCAL_PROXIES)  # le réglage habituel d'uvicorn l'emporte
    # Un navigateur ouvert garde sa connexion de mise à jour en direct : à l'arrêt, elle est coupée au bout de
    # 3 s, puis le wiki s'arrête proprement (résumés des pages enregistrés) au lieu d'attendre indéfiniment.
    certificate, key = os.environ.get("WIKI_SSL_CERT"), os.environ.get("WIKI_SSL_KEY")
    if bool(certificate) != bool(key):
        raise SystemExit("WIKI_SSL_CERT et WIKI_SSL_KEY vont ensemble : donnez le certificat ET sa clé (fichiers .pem).")
    return uvicorn.Config(
        app, host=host, port=PORT, forwarded_allow_ips=proxies, timeout_graceful_shutdown=3,
        ssl_certfile=certificate, ssl_keyfile=key,
    )


def run() -> None:
    load_env(ENV_FILE)
    host = os.environ.get("WIKI_HOST", "127.0.0.1")
    server = uvicorn.Server(server_config(build_app(), host))
    server.run(sockets=[listening_socket(host, PORT)])

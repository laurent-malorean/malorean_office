from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from wiki.infrastructure.accounts import FileAccounts
from wiki.main import build_app, load_env, secret_key


@pytest.fixture
def setup(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    for name in ("WIKI_SECRET_KEY", "WIKI_ACCOUNTS", "WIKI_SECURE_COOKIES", "WIKI_API_KEYS"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / "ws/doc/wiki/accueil").mkdir(parents=True)
    (tmp_path / "ws/doc/wiki/accueil.md").write_text("---\ntitle: Accueil\n---\nDu **gras**.", encoding="utf-8")
    (tmp_path / "ws/doc/wiki/accueil/fille.md").write_text("Texte.", encoding="utf-8")
    FileAccounts(tmp_path / "comptes.txt").save("laurent", "s3cret")
    return tmp_path


def app_for(root: Path) -> TestClient:
    return TestClient(
        build_app(workspaces_root=root / "ws", accounts_path=root / "comptes.txt", env_file=root / ".env")
    )


def test_app_reads_markdown_files_end_to_end_once_logged_in(setup):
    client = app_for(setup)
    assert client.get("/api/workspaces/doc/pages/accueil").status_code == 401

    client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})
    page = client.get("/api/workspaces/doc/pages/accueil").json()

    assert page["title"] == "Accueil"
    assert page["blocks"][0]["spans"][1] == {"text": "gras", "marks": ["bold"]}
    assert page["children"] == [{"id": "accueil/fille", "title": "fille"}]


def test_web_front_is_served_at_root(setup):
    response = app_for(setup).get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_secret_key_is_created_once_in_the_env_file_and_reused(setup):
    env = setup / ".env"

    first = secret_key(env)
    assert f"WIKI_SECRET_KEY={first}" in env.read_text(encoding="utf-8")
    assert secret_key(env) == first
    assert len(first) >= 40


def test_sessions_survive_a_restart_with_the_same_secret_key(setup):
    client = app_for(setup)
    client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})

    restarted = app_for(setup)
    restarted.cookies = client.cookies

    assert restarted.get("/api/workspaces").status_code == 200


def test_load_env_reads_simple_assignments_without_overriding_the_environment(setup, monkeypatch):
    (setup / ".env").write_text("# commentaire\nWIKI_A=1\nWIKI_B = deux \nWIKI_C=\"trois\"\n", encoding="utf-8")
    monkeypatch.setenv("WIKI_A", "deja")
    monkeypatch.delenv("WIKI_B", raising=False)  # restaurées après le test
    monkeypatch.delenv("WIKI_C", raising=False)

    load_env(setup / ".env")

    import os

    assert (os.environ["WIKI_A"], os.environ["WIKI_B"], os.environ["WIKI_C"]) == ("deja", "deux", "trois")


def test_api_keys_are_wired(setup, monkeypatch):
    from wiki.infrastructure.api_keys import FileApiKeys

    key = FileApiKeys(setup / "cles.txt").create("chatgpt", "doc")
    monkeypatch.setenv("WIKI_API_KEYS", str(setup / "cles.txt"))
    client = app_for(setup)

    assert client.get("/api/workspaces", headers={"Authorization": f"Bearer {key}"}).status_code == 200
    assert client.get("/api/workspaces", headers={"Authorization": "Bearer wiki_fausse"}).status_code == 401


def test_api_keys_in_mcp_addresses_never_reach_the_logs():
    import logging

    from wiki.main import HideApiKeys

    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
        ("1.2.3.4:5", "POST", "/api/mcp/wiki_secret-Cle_123?x=1", "1.1", 200), None,
    )

    assert HideApiKeys().filter(record)
    assert "wiki_secret" not in record.getMessage()
    assert "/api/mcp/•••?x=1" in record.getMessage()


def test_listening_on_all_addresses_accepts_ipv4_and_ipv6():
    import socket

    from wiki.main import listening_socket

    server = listening_socket("::", 0)
    port = server.getsockname()[1]
    server.listen()
    try:
        for family, address in [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")]:
            with socket.socket(family) as client:
                client.connect((address, port))
    finally:
        server.close()


@pytest.mark.parametrize("proxy", ["127.0.0.1", "::1", "::ffff:127.0.0.1"])
def test_local_proxy_forwards_the_real_client_address_even_on_a_dual_stack_socket(proxy, monkeypatch):
    """Avec WIKI_HOST=::, Tailscale Funnel arrive par « ::ffff:127.0.0.1 » : l'adresse réelle du visiteur
    (X-Forwarded-For) doit quand même être retenue, sinon tout Internet partage un seul compteur d'essais."""
    import asyncio
    from concurrent.futures import ThreadPoolExecutor

    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    from wiki.main import server_config

    monkeypatch.delenv("FORWARDED_ALLOW_IPS", raising=False)
    seen = {}

    async def app(scope, receive, send):
        seen["client"] = scope["client"]

    config = server_config(app, "::")
    middleware = ProxyHeadersMiddleware(app, trusted_hosts=config.forwarded_allow_ips)
    scope = {"type": "http", "client": (proxy, 1234), "headers": [(b"x-forwarded-for", b"203.0.113.7")]}
    # Dans son propre fil : les tests du navigateur laissent une boucle asyncio active dans celui-ci.
    with ThreadPoolExecutor() as executor:
        executor.submit(asyncio.run, middleware(scope, None, None)).result()

    assert seen["client"][0] == "203.0.113.7"


def test_the_usual_proxy_setting_wins_over_the_default(monkeypatch):
    from wiki.main import server_config

    monkeypatch.setenv("FORWARDED_ALLOW_IPS", "10.0.0.1")

    assert server_config(lambda *_: None, "::").forwarded_allow_ips == "10.0.0.1"


def test_stopping_does_not_wait_forever_for_open_browsers():
    """Un navigateur ouvert garde sa connexion de mise à jour en direct : sans limite, l'arrêt attendrait toujours."""
    from wiki.main import server_config

    assert server_config(lambda *_: None, "::").timeout_graceful_shutdown == 3


def test_the_wiki_serves_https_when_a_certificate_and_its_key_are_given(monkeypatch):
    """Pour essayer le wiki depuis un téléphone du même réseau : le micro (dictée) exige du HTTPS."""
    from wiki.main import server_config

    monkeypatch.setenv("WIKI_SSL_CERT", "certificat.pem")
    monkeypatch.setenv("WIKI_SSL_KEY", "cle.pem")

    config = server_config(lambda *_: None, "0.0.0.0")

    assert (config.ssl_certfile, config.ssl_keyfile) == ("certificat.pem", "cle.pem")


def test_the_wiki_serves_plain_http_without_a_certificate(monkeypatch):
    from wiki.main import server_config

    monkeypatch.delenv("WIKI_SSL_CERT", raising=False)
    monkeypatch.delenv("WIKI_SSL_KEY", raising=False)

    assert server_config(lambda *_: None, "::").ssl_certfile is None


def test_a_certificate_without_its_key_is_refused_with_a_clear_message(monkeypatch):
    from wiki.main import server_config

    monkeypatch.setenv("WIKI_SSL_CERT", "certificat.pem")
    monkeypatch.delenv("WIKI_SSL_KEY", raising=False)

    with pytest.raises(SystemExit, match="WIKI_SSL_KEY"):
        server_config(lambda *_: None, "::")


def test_the_attachment_size_limit_comes_from_the_settings(setup, monkeypatch):
    monkeypatch.setenv("WIKI_MAX_ATTACHMENT_MB", "1")
    client = app_for(setup)
    client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})
    page = client.get("/api/workspaces/doc/pages/accueil").json()

    response = client.post(
        "/api/workspaces/doc/attachments/accueil",
        params={"name": "gros.bin", "position": 0, "version": page["version"]},
        content=b"x" * (1024 * 1024 + 1),
    )

    assert response.status_code == 413


def test_the_pdf_import_is_wired(setup):
    client = app_for(setup)
    client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})
    page = client.get("/api/workspaces/doc/pages/accueil").json()

    response = client.post(
        "/api/workspaces/doc/imports/accueil",
        json={"url": "http://127.0.0.1/x.pdf", "title": "X", "position": 0, "version": page["version"]},
    )

    # Branché (pas 503) ; et l'adresse de la machine elle-même est refusée.
    assert response.status_code == 422
    assert "réseau local" in response.json()["detail"]


def test_starting_the_wiki_does_not_load_the_pdf_library():
    # Lourde (modèle ONNX) : chargée seulement à la première transcription, pas au démarrage (Raspberry Pi).
    import subprocess
    import sys

    code = "import sys, wiki.main; print(any(m in sys.modules for m in ('pymupdf4llm', 'onnxruntime', 'pymupdf', 'trafilatura', 'playwright')))"
    loaded = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()

    assert loaded == "False"


def test_the_page_import_is_wired(setup):
    client = app_for(setup)
    client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})
    page = client.get("/api/workspaces/doc/pages/accueil").json()

    response = client.post(
        "/api/workspaces/doc/web-imports/accueil",
        json={"url": "http://192.168.1.1/admin", "title": "X", "position": 0, "version": page["version"]},
    )

    assert response.status_code == 422
    assert "réseau local" in response.json()["detail"]


@pytest.mark.parametrize(("value", "on"), [(None, False), ("0", False), ("1", True)])
def test_the_browser_import_is_on_only_when_the_setting_says_so(monkeypatch, value, on):
    from wiki.infrastructure.web_browser import BrowserRenderer
    from wiki.main import page_browser

    monkeypatch.delenv("WIKI_IMPORT_NAVIGATEUR", raising=False)
    if value is not None:
        monkeypatch.setenv("WIKI_IMPORT_NAVIGATEUR", value)

    assert isinstance(page_browser(), BrowserRenderer) is on


def test_a_change_made_in_the_wiki_becomes_a_git_version_signed_by_its_author(setup):
    import subprocess
    import time

    with app_for(setup) as client:
        client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})
        time.sleep(0.5)  # la surveillance des fichiers démarre
        version = client.get("/api/workspaces/doc/source/accueil").json()["version"]
        client.put("/api/workspaces/doc/source/accueil", json={"markdown": "Version 2.", "version": version})

        log = ""
        for _ in range(100):
            if (setup / "ws/doc/wiki/.git").is_dir():
                log = subprocess.run(["git", "-C", str(setup / "ws/doc/wiki"), "log", "--format=%an|%s"],
                                     capture_output=True, text=True).stdout
                if log:
                    break
            time.sleep(0.1)

    assert log.splitlines()[0] == "laurent|Modifié : accueil"


def test_workspaces_in_the_old_layout_are_moved_into_their_wiki_folder_at_startup(setup):
    old = setup / "ancien"
    (old / "doc/accueil").mkdir(parents=True)
    (old / "doc/accueil.md").write_text("---\ntitle: Accueil\n---\nAncien rangement.", encoding="utf-8")
    (old / "doc/accueil/fille.md").write_text("---\ntitle: Fille\n---\n", encoding="utf-8")

    client = TestClient(build_app(workspaces_root=old, accounts_path=setup / "comptes.txt", env_file=setup / ".env"))
    client.post("/api/connexion", json={"login": "laurent", "password": "s3cret"})

    assert (old / "doc/wiki/accueil/fille.md").is_file()
    assert client.get("/api/workspaces/doc/pages/accueil/fille").json()["title"] == "Fille"


def test_the_wiki_log_gives_the_time_of_each_message(setup):
    import logging
    import re

    app_for(setup)

    from wiki.main import TimestampedOutput

    [output] = [h for h in logging.getLogger("wiki").handlers if isinstance(h, TimestampedOutput)]
    record = logging.LogRecord("wiki", logging.WARNING, "", 0, "connexion refusée", (), None)
    assert re.match(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} WARNING connexion refusée$", output.format(record))


def test_starting_twice_does_not_write_each_message_twice(setup):
    import logging

    from wiki.main import TimestampedOutput

    app_for(setup)
    app_for(setup)

    assert sum(isinstance(h, TimestampedOutput) for h in logging.getLogger("wiki").handlers) == 1


def test_wiki_messages_are_not_written_a_second_time_without_the_time(setup):
    # La bibliothèque MCP installe un journal général sans l'heure : les messages du wiki n'y passent pas.
    import logging

    app_for(setup)

    assert logging.getLogger().handlers
    assert not logging.getLogger("wiki").propagate

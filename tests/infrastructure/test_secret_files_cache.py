"""Comptes, clés d'API et sessions fermées sont consultés à chaque requête :
leur fichier n'est relu que s'il a changé, par exemple par « wiki-compte » dans un autre processus."""

import os
import time
from pathlib import Path

import pytest

from wiki.application.ports import ApiKey
from wiki.infrastructure.accounts import FileAccounts
from wiki.infrastructure.api_keys import FileApiKeys
from wiki.infrastructure.revoked_sessions import FileRevokedSessions


def settle(path: Path) -> None:
    """Fichier modifié il y a longtemps : seule une modification récente oblige à le relire à chaque fois."""
    old = time.time() - 60
    os.utime(path, (old, old))


@pytest.fixture
def reads(monkeypatch) -> list[str]:
    names: list[str] = []
    read_text = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: names.append(self.name) or read_text(self, *a, **k))
    return names


def test_accounts_file_is_read_again_only_once_changed(tmp_path: Path, reads):
    path = tmp_path / "comptes.txt"
    FileAccounts(path).save("laurent", "s3cret")
    settle(path)
    accounts = FileAccounts(path)
    reads.clear()

    for _ in range(5):
        accounts.session_stamp("laurent")
    assert reads == ["comptes.txt"]

    FileAccounts(path).remove("laurent")  # autre processus
    assert accounts.session_stamp("laurent") is None


def test_api_keys_file_is_read_again_only_once_changed(tmp_path: Path, reads):
    path = tmp_path / "cles.txt"
    key = FileApiKeys(path).create("chatgpt", "doc")
    settle(path)
    keys = FileApiKeys(path)
    reads.clear()

    for _ in range(5):
        assert keys.identify(key) == ApiKey("chatgpt", "doc")
    assert reads == ["cles.txt"]

    FileApiKeys(path).remove("chatgpt")
    assert keys.identify(key) is None


def test_revoked_sessions_file_is_read_again_only_once_changed(tmp_path: Path, reads):
    path = tmp_path / "sessions-revoquees.txt"
    revoked = FileRevokedSessions(path, clock=lambda: 100)
    revoked.revoke("a", expires=200)
    settle(path)
    reads.clear()

    for _ in range(5):
        assert revoked.is_revoked("a")
    assert reads == ["sessions-revoquees.txt"]

    FileRevokedSessions(path, clock=lambda: 100).revoke("b", expires=200)
    assert revoked.is_revoked("b")


def test_a_file_changed_just_now_is_always_read_again(tmp_path: Path, reads):
    """Date, taille et inode peuvent ne pas changer entre deux écritures rapprochées (horloge du système de
    fichiers à la seconde, inode réutilisé) : un mot de passe changé ne doit jamais passer inaperçu."""
    path = tmp_path / "comptes.txt"
    FileAccounts(path).save("laurent", "s3cret")
    accounts = FileAccounts(path)
    reads.clear()

    for _ in range(3):
        accounts.session_stamp("laurent")

    assert reads == ["comptes.txt"] * 3

from pathlib import Path

from wiki.infrastructure.accounts import FileAccounts
from wiki.infrastructure.revoked_sessions import FileRevokedSessions


def test_a_revoked_session_stays_revoked_after_a_restart(tmp_path: Path):
    path = tmp_path / "_SECRET" / "sessions-revoquees.txt"
    FileRevokedSessions(path, clock=lambda: 100).revoke("abc", expires=200)

    again = FileRevokedSessions(path, clock=lambda: 150)

    assert again.is_revoked("abc")
    assert not again.is_revoked("autre")


def test_expired_revocations_are_forgotten(tmp_path: Path):
    path = tmp_path / "sessions-revoquees.txt"
    now = [100]
    revoked = FileRevokedSessions(path, clock=lambda: now[0])
    revoked.revoke("ancienne", expires=150)

    now[0] = 200
    revoked.revoke("nouvelle", expires=300)

    assert "ancienne" not in path.read_text(encoding="utf-8")
    assert revoked.is_revoked("nouvelle")


def test_session_stamp_changes_with_the_password_and_disappears_with_the_account(tmp_path: Path):
    accounts = FileAccounts(tmp_path / "comptes.txt")
    accounts.save("laurent", "un")
    first = accounts.session_stamp("laurent")

    accounts.save("laurent", "deux")
    second = accounts.session_stamp("laurent")
    accounts.remove("laurent")

    assert first and second and first != second
    assert accounts.session_stamp("laurent") is None

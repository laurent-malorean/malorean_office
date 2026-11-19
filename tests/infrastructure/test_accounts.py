from pathlib import Path

import pytest

from wiki.infrastructure.accounts import FileAccounts, hash_password, verify_password


def test_a_password_hash_verifies_only_the_same_password():
    stored = hash_password("correct horse")

    assert verify_password("correct horse", stored)
    assert not verify_password("Correct horse", stored)
    assert "correct horse" not in stored


def test_two_hashes_of_the_same_password_differ_thanks_to_the_salt():
    assert hash_password("x") != hash_password("x")


def test_a_malformed_hash_never_verifies():
    assert not verify_password("x", "n'importe quoi")


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "_SECRET" / "comptes.txt"


def test_add_then_check_an_account(path):
    accounts = FileAccounts(path)

    accounts.save("laurent", "s3cret")

    assert accounts.check("laurent", "s3cret")
    assert not accounts.check("laurent", "autre")
    assert not accounts.check("inconnu", "s3cret")
    assert "s3cret" not in path.read_text(encoding="utf-8")


def test_saving_an_existing_login_changes_its_password(path):
    accounts = FileAccounts(path)
    accounts.save("laurent", "ancien")

    accounts.save("laurent", "nouveau")

    assert accounts.check("laurent", "nouveau")
    assert not accounts.check("laurent", "ancien")
    assert accounts.logins() == ["laurent"]


def test_remove_an_account(path):
    accounts = FileAccounts(path)
    accounts.save("laurent", "x")
    accounts.save("marie", "y")

    assert accounts.remove("laurent")
    assert not accounts.remove("laurent")
    assert accounts.logins() == ["marie"]


def test_missing_file_means_no_account(path):
    assert FileAccounts(path).logins() == []
    assert not FileAccounts(path).check("laurent", "x")


def test_comments_and_malformed_lines_are_ignored(path):
    path.parent.mkdir(parents=True)
    path.write_text(f"# comptes\n\nsans-deux-points\nlaurent:{hash_password('x')}\n", encoding="utf-8")

    assert FileAccounts(path).logins() == ["laurent"]
    assert FileAccounts(path).check("laurent", "x")


@pytest.mark.parametrize("login", ["", "avec espace", "a:b", "é"])
def test_invalid_logins_are_refused(path, login):
    with pytest.raises(ValueError):
        FileAccounts(path).save(login, "x")


def test_empty_password_is_refused(path):
    with pytest.raises(ValueError):
        FileAccounts(path).save("laurent", "")

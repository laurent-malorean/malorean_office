from pathlib import Path

import pytest

from wiki.accounts_cli import main
from wiki.infrastructure.accounts import FileAccounts


@pytest.fixture
def path(tmp_path: Path, monkeypatch) -> Path:
    path = tmp_path / "comptes.txt"
    monkeypatch.setenv("WIKI_ACCOUNTS", str(path))
    return path


LONG = "cheval-agrafe-pile"


def answers(monkeypatch, *values):
    replies = iter(values)
    monkeypatch.setattr("wiki.accounts_cli.getpass", lambda prompt="": next(replies))


def test_add_an_account_asks_the_password_twice(path, monkeypatch, capsys):
    answers(monkeypatch, LONG, LONG)

    assert main(["ajouter", "laurent"]) == 0

    assert FileAccounts(path).check("laurent", LONG)
    assert "laurent" in capsys.readouterr().out


def test_passwords_that_differ_are_refused(path, monkeypatch, capsys):
    answers(monkeypatch, "un", "deux")

    assert main(["ajouter", "laurent"]) == 1
    assert FileAccounts(path).logins() == []
    assert "ne correspondent pas" in capsys.readouterr().err


def test_list_and_remove(path, monkeypatch, capsys):
    FileAccounts(path).save("laurent", "x")
    FileAccounts(path).save("marie", "y")

    assert main(["lister"]) == 0
    assert capsys.readouterr().out.split() == ["laurent", "marie"]
    assert main(["supprimer", "marie"]) == 0
    assert FileAccounts(path).logins() == ["laurent"]
    assert main(["supprimer", "marie"]) == 1


def test_a_password_under_twelve_characters_is_refused(path, monkeypatch, capsys):
    answers(monkeypatch, "onze-carac.", "onze-carac.")

    assert main(["ajouter", "laurent"]) == 1
    assert FileAccounts(path).logins() == []
    assert "12 caractères" in capsys.readouterr().err


def test_a_password_of_twelve_characters_is_accepted(path, monkeypatch):
    answers(monkeypatch, "douze-carac.", "douze-carac.")

    assert main(["ajouter", "laurent"]) == 0

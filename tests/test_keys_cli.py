from pathlib import Path

import pytest

from wiki.infrastructure.api_keys import FileApiKeys
from wiki.keys_cli import main


@pytest.fixture
def path(tmp_path: Path, monkeypatch) -> Path:
    path = tmp_path / "cles.txt"
    monkeypatch.setenv("WIKI_API_KEYS", str(path))
    return path


def test_create_prints_the_key_once(path, capsys):
    assert main(["creer", "chatgpt"]) == 0

    key = next(word for word in capsys.readouterr().out.split() if word.startswith("wiki_"))
    assert FileApiKeys(path).identify(key) == "chatgpt"


def test_list_and_remove(path, capsys):
    FileApiKeys(path).create("chatgpt")

    assert main(["lister"]) == 0
    assert capsys.readouterr().out.split() == ["chatgpt"]
    assert main(["supprimer", "chatgpt"]) == 0
    assert FileApiKeys(path).names() == []
    assert main(["supprimer", "chatgpt"]) == 1

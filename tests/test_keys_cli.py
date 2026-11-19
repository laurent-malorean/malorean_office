from contextlib import nullcontext
from pathlib import Path

import pytest

from wiki.application.ports import ApiKey
from wiki.infrastructure.api_keys import FileApiKeys
from wiki.keys_cli import main


@pytest.fixture
def path(tmp_path: Path, monkeypatch) -> Path:
    path = tmp_path / "cles.txt"
    workspaces = tmp_path / "workspaces"
    for name in ("doc", "notes", "flamenco"):
        (workspaces / name / "wiki").mkdir(parents=True)
        (workspaces / name / "wiki" / "accueil.md").write_text("---\ntitle: Accueil\n---\n", encoding="utf-8")
    monkeypatch.setenv("WIKI_API_KEYS", str(path))
    monkeypatch.setenv("WIKI_WORKSPACES", str(workspaces))
    return path


def test_create_prints_the_key_once(path, capsys):
    assert main(["creer", "chatgpt", "--workspace", "doc"]) == 0

    key = next(word for word in capsys.readouterr().out.split() if word.startswith("wiki_"))
    assert FileApiKeys(path).identify(key) == ApiKey("chatgpt", "doc")


def test_the_workspace_is_required(path, capsys):
    with pytest.raises(SystemExit):
        main(["creer", "chatgpt"])
    assert FileApiKeys(path).all() == []


def test_an_unknown_workspace_is_refused(path, capsys):
    assert main(["creer", "chatgpt", "--workspace", "inconnu"]) == 1

    assert "inconnu" in capsys.readouterr().err
    assert FileApiKeys(path).all() == []


def test_list_and_remove(path, capsys):
    FileApiKeys(path).create("chatgpt", "doc")

    assert main(["lister"]) == 0
    assert capsys.readouterr().out.split() == ["chatgpt", "doc"]
    assert main(["supprimer", "chatgpt"]) == 0
    assert FileApiKeys(path).all() == []
    assert main(["supprimer", "chatgpt"]) == 1


# --- Plusieurs workspaces par clé ---


def test_create_a_key_for_several_workspaces(path, capsys):
    assert main(["creer", "chatgpt", "--workspace", "doc", "--workspace", "notes"]) == 0

    key = next(word for word in capsys.readouterr().out.split() if word.startswith("wiki_"))
    assert FileApiKeys(path).identify(key) == ApiKey("chatgpt", ("doc", "notes"))


def test_change_the_workspaces_of_a_key_without_changing_it(path, capsys):
    key = FileApiKeys(path).create("chatgpt", "doc")

    assert main(["workspaces", "chatgpt", "doc", "notes", "flamenco"]) == 0

    assert FileApiKeys(path).identify(key) == ApiKey("chatgpt", ("doc", "notes", "flamenco"))
    assert "doc, notes, flamenco" in capsys.readouterr().out
    assert main(["lister"]) == 0
    assert capsys.readouterr().out.split() == ["chatgpt", "doc,notes,flamenco"]


@pytest.mark.parametrize("arguments", [["inconnue", "doc"], ["chatgpt", "doc", "inconnu"], ["chatgpt"]])
def test_changing_the_workspaces_is_refused_for_an_unknown_key_or_workspace(path, capsys, arguments):
    key = FileApiKeys(path).create("chatgpt", "doc")

    with pytest.raises(SystemExit) if arguments == ["chatgpt"] else nullcontext():
        assert main(["workspaces", *arguments]) == 1

    assert FileApiKeys(path).identify(key) == ApiKey("chatgpt", "doc")


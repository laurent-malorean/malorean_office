from pathlib import Path

import pytest

from wiki.application.ports import ApiKey
from wiki.infrastructure.api_keys import FileApiKeys


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "_SECRET" / "cles-api.txt"


@pytest.fixture
def keys(path) -> FileApiKeys:
    return FileApiKeys(path)


def test_a_new_key_identifies_its_name_and_workspace_and_is_never_stored(keys, path):
    key = keys.create("chatgpt", "doc")

    assert key.startswith("wiki_") and len(key) > 40
    assert keys.identify(key) == ApiKey("chatgpt", "doc")
    assert key not in path.read_text(encoding="utf-8")


def test_unknown_or_altered_keys_identify_nobody(keys):
    key = keys.create("chatgpt", "doc")

    assert keys.identify(key[:-1] + ("A" if key[-1] != "A" else "B")) is None
    assert keys.identify("") is None
    assert keys.identify("n'importe quoi") is None


def test_creating_a_key_again_replaces_the_old_one(keys):
    old = keys.create("chatgpt", "doc")
    new = keys.create("chatgpt", "notes")

    assert keys.identify(old) is None
    assert keys.identify(new) == ApiKey("chatgpt", "notes")
    assert keys.all() == [ApiKey("chatgpt", "notes")]


def test_keys_are_listed_with_their_workspace(keys):
    keys.create("notes-gpt", "notes")
    keys.create("doc-gpt", "doc")

    assert keys.all() == [ApiKey("doc-gpt", "doc"), ApiKey("notes-gpt", "notes")]


def test_removing_a_key_cuts_access(keys):
    key = keys.create("chatgpt", "doc")

    assert keys.remove("chatgpt")
    assert keys.identify(key) is None
    assert not keys.remove("chatgpt")


def test_missing_file_means_no_key(keys):
    assert keys.all() == []
    assert keys.identify("wiki_x") is None


def test_an_old_key_without_workspace_is_refused(keys, path):
    key = keys.create("chatgpt", "doc")
    fingerprint = path.read_text(encoding="utf-8").splitlines()[-1].rsplit(":", 1)[1]
    path.write_text(f"chatgpt:{fingerprint}\n", encoding="utf-8")

    assert keys.identify(key) is None
    assert keys.all() == []


@pytest.mark.parametrize("name", ["", "avec espace", "a:b"])
def test_invalid_names_are_refused(keys, name):
    with pytest.raises(ValueError):
        keys.create(name, "doc")


@pytest.mark.parametrize("workspace", ["", "avec espace", "a:b", "../doc"])
def test_invalid_workspaces_are_refused(keys, workspace):
    with pytest.raises(ValueError):
        keys.create("chatgpt", workspace)


# --- Une clé, plusieurs workspaces : le premier sert par défaut ---


def test_a_key_can_give_access_to_several_workspaces(keys, path):
    key = keys.create("chatgpt", ["exemple1", "LDE-CONTEXT", "flamenco"])

    found = keys.identify(key)
    assert found.workspaces == ("exemple1", "LDE-CONTEXT", "flamenco")
    assert found.workspace == "exemple1"  # par défaut
    assert path.read_text(encoding="utf-8").splitlines()[-1].startswith("chatgpt:exemple1,LDE-CONTEXT,flamenco:")


def test_the_workspaces_of_a_key_change_without_changing_the_key(keys):
    key = keys.create("chatgpt", "exemple1")

    assert keys.set_workspaces("chatgpt", ["exemple1", "flamenco"])
    assert keys.identify(key) == ApiKey("chatgpt", ("exemple1", "flamenco"))
    assert not keys.set_workspaces("inconnue", ["exemple1"])


@pytest.mark.parametrize("workspaces", [[], ["doc", "doc"], ["doc", "a b"]])
def test_an_invalid_list_of_workspaces_is_refused(keys, workspaces):
    keys.create("chatgpt", "doc")

    with pytest.raises(ValueError):
        keys.set_workspaces("chatgpt", workspaces)


def test_a_key_line_written_by_hand_with_several_workspaces_is_read(keys, path):
    key = keys.create("chatgpt", "doc")
    fingerprint = path.read_text(encoding="utf-8").splitlines()[-1].rsplit(":", 1)[1]
    path.write_text(f"chatgpt:exemple1,LDE-CONTEXT,flamenco:{fingerprint}\n", encoding="utf-8")

    assert keys.identify(key).workspaces == ("exemple1", "LDE-CONTEXT", "flamenco")

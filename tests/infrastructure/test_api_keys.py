from pathlib import Path

import pytest

from wiki.infrastructure.api_keys import FileApiKeys


@pytest.fixture
def keys(tmp_path: Path) -> FileApiKeys:
    return FileApiKeys(tmp_path / "_SECRET" / "cles-api.txt")


def test_a_new_key_identifies_its_name_and_is_never_stored(keys, tmp_path):
    key = keys.create("chatgpt")

    assert key.startswith("wiki_") and len(key) > 40
    assert keys.identify(key) == "chatgpt"
    assert key not in (tmp_path / "_SECRET" / "cles-api.txt").read_text(encoding="utf-8")


def test_unknown_or_altered_keys_identify_nobody(keys):
    key = keys.create("chatgpt")

    assert keys.identify(key[:-1] + ("A" if key[-1] != "A" else "B")) is None
    assert keys.identify("") is None
    assert keys.identify("n'importe quoi") is None


def test_creating_a_key_again_replaces_the_old_one(keys):
    old = keys.create("chatgpt")
    new = keys.create("chatgpt")

    assert keys.identify(old) is None
    assert keys.identify(new) == "chatgpt"
    assert keys.names() == ["chatgpt"]


def test_removing_a_key_cuts_access(keys):
    key = keys.create("chatgpt")

    assert keys.remove("chatgpt")
    assert keys.identify(key) is None
    assert not keys.remove("chatgpt")


def test_missing_file_means_no_key(keys):
    assert keys.names() == []
    assert keys.identify("wiki_x") is None


@pytest.mark.parametrize("name", ["", "avec espace", "a:b"])
def test_invalid_names_are_refused(keys, name):
    with pytest.raises(ValueError):
        keys.create(name)

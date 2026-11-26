"""Réglages communs à tous les tests."""

import pytest

# Variables que git donne à un crochet (pre-commit) : sans elles retirées, les tests qui créent leur propre dépôt git
# agiraient sur le dépôt qu'on est en train de commiter (c'est le cas dans un worktree).
_GIT_REPOSITORY_VARIABLES = (
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
)


@pytest.fixture(autouse=True)
def _tests_do_not_inherit_the_repository_of_the_commit(monkeypatch):
    for name in _GIT_REPOSITORY_VARIABLES:
        monkeypatch.delenv(name, raising=False)

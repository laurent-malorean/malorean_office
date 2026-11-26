"""Réglages communs à tous les tests."""

import pytest

# Quand git lance le pré-commit (surtout depuis un worktree), il donne à ses sous-processus l'index et le dépôt du commit
# en cours : les tests qui créent leurs propres dépôts git les liraient à la place des leurs.
_GIT_REPOSITORY_VARIABLES = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX")


@pytest.fixture(autouse=True)
def _tests_do_not_see_the_repository_of_the_commit_in_progress(monkeypatch):
    for name in _GIT_REPOSITORY_VARIABLES:
        monkeypatch.delenv(name, raising=False)

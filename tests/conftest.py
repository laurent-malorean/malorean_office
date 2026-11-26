"""Réglages communs à tous les tests."""

import os

# Quand git lance le pré-commit (surtout depuis un worktree), il donne à ses sous-processus l'index et le dépôt du commit
# en cours : les tests qui créent leurs propres dépôts git les liraient à la place des leurs, et un enregistrement fait
# par le wiki pendant un test (tâche de fond, entre deux tests) écraserait l'index du commit en cours. On les retire une
# fois pour toute la session, avant que quoi que ce soit ne démarre, et on ne les remet jamais.
for _name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX"):
    os.environ.pop(_name, None)

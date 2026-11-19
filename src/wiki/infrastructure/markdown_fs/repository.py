"""Workspaces stockés en fichiers Markdown. Le wiki d'un workspace est dans son dossier wiki/ (le workspace
accueillera d'autres outils, chacun dans son dossier) :

    <racine>/<workspace>/wiki/<principale>.md        page principale (seul .md à la racine du wiki)
    <racine>/<workspace>/wiki/<principale>/<x>.md    enfants : les enfants de x.md sont dans x/
    <racine>/<workspace>/wiki/.corbeille/<entrée>/   pages supprimées : x.md, x/ et entry.json

Une page lue est gardée en mémoire tant que son fichier ne change pas (même date, taille et inode) :
une modification faite hors du wiki est vue à l'appel suivant. Un fichier modifié il y a moins de
deux secondes est relu à chaque fois (voir watched_file).
"""

from __future__ import annotations

from pathlib import Path

from wiki.infrastructure.markdown_fs.attachments import AttachmentFiles
from wiki.infrastructure.markdown_fs.files import WIKI, WikiFiles
from wiki.infrastructure.markdown_fs.intents import IntentFiles
from wiki.infrastructure.markdown_fs.moves import MoveFiles
from wiki.infrastructure.markdown_fs.page_files import PageFiles
from wiki.infrastructure.markdown_fs.trash import TrashFiles
from wiki.infrastructure.markdown_fs.typed_pages import TypedPageFiles

__all__ = ["WIKI", "FileSystemWorkspaceRepository"]


class FileSystemWorkspaceRepository(PageFiles, AttachmentFiles, TrashFiles, MoveFiles, TypedPageFiles, IntentFiles):
    """Le dépôt complet (port WorkspaceRepository), fait de ses rôles ; chacun est dans son module, sur la base
    commune de files.py (emplacements, mémoire des fichiers lus, verrou d'écriture)."""

    def __init__(self, root: Path, keep_indexes: bool = False) -> None:
        """keep_indexes : les index de chaque workspace sont gardés d'un lancement à l'autre, dans son dossier."""
        WikiFiles.__init__(self, root, keep_indexes)

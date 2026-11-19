"""Passage au rangement par outil : avant, les pages d'un workspace étaient à sa racine ; elles sont maintenant dans son
dossier wiki/ (le workspace accueillera d'autres outils). Fait au démarrage : un workspace qui a une page (.md) à sa
racine y est rangé avec tout son contenu (sous-pages, pièces jointes, corbeille, historique git, dont les chemins
ne changent pas)."""

from __future__ import annotations

import os
from pathlib import Path

from wiki.infrastructure.markdown_fs.repository import WIKI


def move_old_workspaces_into_wiki(root: Path) -> list[str]:
    """Range les workspaces à l'ancien rangement ; rend leurs noms."""
    moved = []
    for directory in sorted(root.iterdir()):
        if directory.name.startswith(".") or not directory.is_dir():
            continue
        if not any(f.suffix == ".md" and f.is_file() and not f.name.startswith(".") for f in directory.iterdir()):
            continue  # déjà rangé, ou pas un workspace
        if (directory / WIKI).is_dir() and not (directory / f"{WIKI}.md").is_file():
            continue  # déjà rangé : un .md à la racine y a été posé après coup (à la main, par un autre outil)
        # Dossier provisoire : la page principale peut s'appeler « wiki » (wiki.md, et ses sous-pages dans wiki/).
        provisional = directory / f".{WIKI}-migration"
        provisional.mkdir(exist_ok=True)
        for entry in list(directory.iterdir()):
            if entry != provisional:
                os.replace(entry, provisional / entry.name)
        os.replace(provisional, directory / WIKI)
        moved.append(directory.name)
    return moved

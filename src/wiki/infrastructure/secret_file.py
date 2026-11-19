"""L'écriture d'un fichier secret (comptes, clés d'API, sessions révoquées) : le dossier est créé, le texte écrit dans
un fichier temporaire, lisible par son seul propriétaire, puis substitué au fichier : jamais de fichier à moitié écrit."""

from __future__ import annotations

import os
from pathlib import Path


def write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)

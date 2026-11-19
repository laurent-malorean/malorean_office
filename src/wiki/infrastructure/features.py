"""Fonctionnalités facultatives, propres à chaque machine : fichier fonctionnalites.toml à la racine du projet
(non suivi par git, non copié au déploiement). Absent, ou fonctionnalité non citée : désactivée.

    import_navigateur = true   # import des pages web construites en JavaScript, avec un navigateur sans écran
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

_NAMES = {"import_navigateur": "browser_import"}


class InvalidFeatures(ValueError):
    pass


@dataclass(frozen=True)
class Features:
    browser_import: bool = False


def read_features(path: Path) -> Features:
    if not path.is_file():
        return Features()
    try:
        values = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise InvalidFeatures(f"{path.name} illisible : {error}") from None
    flags = {}
    for name, value in values.items():
        if name not in _NAMES:
            raise InvalidFeatures(f"{path.name} : fonctionnalité inconnue « {name} » (connues : {', '.join(_NAMES)})")
        if not isinstance(value, bool):
            raise InvalidFeatures(f"{path.name} : « {name} » vaut true ou false")
        flags[_NAMES[name]] = value
    return Features(**flags)

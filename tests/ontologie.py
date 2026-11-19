"""Lecture de docs/ontology.md pour les contrôles d'ontologie : les noms « Dans le code » et les mots refusés."""

import re
from pathlib import Path

CODE_SUFFIXES = {".py", ".js", ".mjs", ".html"}
REFUSED_TITLE = "### Mots refusés dans l'interface"
NAME = re.compile(r"`([A-Za-z_][A-Za-z_0-9.]*)`")


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def code_names(ontology: str) -> list[str]:
    """Les noms en code de la dernière colonne des tableaux à trois colonnes (« Dans le code »)."""
    names: list[str] = []
    for line in ontology.splitlines():
        cells = _cells(line) if line.startswith("|") else []
        if len(cells) == 3:
            names += [name.split(".")[0] for name in NAME.findall(cells[2])]
    return sorted(set(names), key=names.index)


def _source_text(roots: list[Path]) -> str:
    files = [f for root in roots for f in root.rglob("*") if f.suffix in CODE_SUFFIXES]
    return "\n".join(f.read_text(encoding="utf-8") for f in files)


def missing_names(ontology: str, roots: list[Path]) -> list[str]:
    source = _source_text(roots)
    return [name for name in code_names(ontology) if not re.search(rf"\b{re.escape(name)}\b", source)]


def refused_words(ontology: str) -> dict[str, str]:
    """Le tableau « Mots refusés dans l'interface » : mot refusé → mot du wiki."""
    if REFUSED_TITLE not in ontology:
        return {}
    words: dict[str, str] = {}
    for line in ontology.split(REFUSED_TITLE)[1].splitlines():
        if line.startswith("#"):
            break
        cells = _cells(line) if line.startswith("|") else []
        if len(cells) == 2 and not set(cells[0]) <= {"-", " "} and cells[0] != "Mot refusé":
            words[cells[0]] = cells[1]
    return words


def _shown_text(file: Path) -> str:
    """Le texte d'un fichier, sans les commentaires ni les mots-clés de recherche (`keys:`), qui ne s'affichent pas."""
    lines = file.read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if not line.lstrip().startswith(("//", "*", "/*")) and "keys:" not in line)


def used_refused_words(ontology: str, web: Path) -> list[str]:
    found: list[str] = []
    for refused, chosen in refused_words(ontology).items():
        pattern = re.compile(rf"\b{re.escape(refused)}s?\b", re.IGNORECASE)
        for file in sorted(f for f in web.rglob("*") if f.suffix in CODE_SUFFIXES):
            if pattern.search(_shown_text(file)):
                found.append(f"{file.relative_to(web)} : « {refused} » — dire « {chosen} »")
    return found

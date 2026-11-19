"""Tests de charge : un workspace généré (100 000 pages par défaut, WIKI_CHARGE_PAGES pour en changer), et les durées
mesurées, résumées à la fin. Lancés seulement sur demande : uv run pytest -m charge"""

from __future__ import annotations

import os
import resource
import sys
import time
from pathlib import Path

import pytest

from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository

PAGES = int(os.environ.get("WIKI_CHARGE_PAGES", "100000"))
SECTIONS, SOUS_SECTIONS = 50, 40  # accueil → 50 sections → 40 sous-sections chacune → les pages
TEXTE = "Paragraphe de texte avec quelques mots pour la recherche, lorem ipsum dolor sit amet. " * 8
WORKSPACE = "charge"
MESURES: list[tuple[str, float, float | None]] = []  # (opération, durée en secondes, durée maximale)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Longs (plusieurs minutes) : lancés seulement par « uv run pytest -m charge », ignorés par toute autre commande."""
    here = Path(__file__).parent
    asked = config.option.markexpr.strip() == "charge"
    for item in items:
        if here in Path(item.fspath).parents:
            item.add_marker(pytest.mark.charge)
            if not asked:
                item.add_marker(pytest.mark.skip(reason="test de charge : uv run pytest -m charge"))


def _ecrire(path: Path, titre: str, liens: list[tuple[str, str]]) -> None:
    path.write_text(
        f"---\ntitle: {titre}\n---\n# {titre}\n\n{TEXTE}\n\n" + "\n\n".join(f"[{t}]({h})" for t, h in liens) + "\n",
        encoding="utf-8",
    )


def generer(racine: Path, pages: int = PAGES) -> int:
    """Un workspace de « pages » pages environ, chaque page liée depuis sa page parente ; rend leur nombre exact."""
    par_sous_section = max(1, round((pages - 1 - SECTIONS - SECTIONS * SOUS_SECTIONS) / (SECTIONS * SOUS_SECTIONS)))
    wiki = racine / WORKSPACE / "wiki"
    (wiki / "accueil").mkdir(parents=True)
    _ecrire(wiki / "accueil.md", "Accueil", [(f"Section {s}", f"accueil/s{s}.md") for s in range(SECTIONS)])
    total = 1
    for s in range(SECTIONS):
        _ecrire(wiki / "accueil" / f"s{s}.md", f"Section {s}", [(f"Sous {s}-{p}", f"s{s}/p{p}.md") for p in range(SOUS_SECTIONS)])
        (wiki / "accueil" / f"s{s}").mkdir()
        total += 1
        for p in range(SOUS_SECTIONS):
            dossier = wiki / "accueil" / f"s{s}"
            _ecrire(dossier / f"p{p}.md", f"Sous {s}-{p}", [(f"Page {s}-{p}-{f}", f"p{p}/f{f}.md") for f in range(par_sous_section)])
            (dossier / f"p{p}").mkdir()
            total += 1
            for f in range(par_sous_section):
                _ecrire(dossier / f"p{p}" / f"f{f}.md", f"Page {s}-{p}-{f}", [("Accueil", "../../../accueil.md")])
                total += 1
    return total


def memoire_mo() -> float:
    """La mémoire maximale prise par le processus des tests, en Mo."""
    pic = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return pic / (1024 * 1024) if sys.platform == "darwin" else pic / 1024  # octets sur macOS, Ko sur Linux


@pytest.fixture(scope="session")
def racine(tmp_path_factory: pytest.TempPathFactory) -> Path:
    racine = tmp_path_factory.mktemp("charge")
    debut = time.perf_counter()
    total = generer(racine)
    MESURES.append((f"génération de {total} pages", time.perf_counter() - debut, None))
    return racine


@pytest.fixture(scope="session")
def repo(racine: Path) -> FileSystemWorkspaceRepository:
    """Le dépôt, ses résumés déjà lus une fois (comme le wiki le fait à son lancement)."""
    repo = FileSystemWorkspaceRepository(racine, outlines_file=racine / ".resumes-des-pages.json")
    debut = time.perf_counter()
    repo.outline(WORKSPACE)
    MESURES.append(("première lecture de toutes les pages", time.perf_counter() - debut, None))
    return repo


def mesurer(nom: str, maximum: float, action):
    """Durée de l'action (la deuxième fois : la première peut remplir les mémoires), notée dans le résumé ; refusée
    au-delà de maximum secondes."""
    action()
    debut = time.perf_counter()
    resultat = action()
    duree = time.perf_counter() - debut
    MESURES.append((nom, duree, maximum))
    assert duree <= maximum, f"{nom} : {duree:.2f} s, au-delà de {maximum} s"
    return resultat


def pytest_terminal_summary(terminalreporter) -> None:
    if not MESURES:
        return
    terminalreporter.section(f"Charge : {PAGES} pages demandées")
    for nom, duree, maximum in MESURES:
        limite = "" if maximum is None else f"  (maximum {maximum} s{'' if duree <= maximum else ', DÉPASSÉ'})"
        terminalreporter.write_line(f"- {nom} : {duree:.2f} s{limite}")
    terminalreporter.write_line(f"- mémoire maximale du processus : {memoire_mo():.0f} Mo")

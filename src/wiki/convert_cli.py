"""Conversion d'un workspace à l'ancien format des CRM et des cartes mentales vers le nouveau, une fois par workspace.

    uv run wiki-convertir <workspace>                  essai à blanc : liste ce qui serait converti, ne modifie rien
    uv run wiki-convertir <workspace> --appliquer      convertit, et enregistre la conversion en UNE version du workspace
    uv run wiki-convertir --tous [--appliquer]         tous les workspaces

À lancer wiki arrêté (voir docs/migration.md) : la commande refuse de tourner si elle voit le serveur écrire. Elle est
idempotente : relancée sur un workspace déjà converti, elle ne change rien et le dit. Elle n'efface aucun fichier, ne touche pas
aux pages ordinaires, et laisse telle quelle (en la listant) toute fiche qu'elle ne sait pas lire. Un retour en arrière : la version
« Avant la conversion » de l'historique du workspace."""

from __future__ import annotations

import argparse
import difflib
import os
import sys
import time
from pathlib import Path

from wiki.infrastructure.conversion import Plan, pages_of, plan_conversion
from wiki.infrastructure.git_history import GitHistory
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository
from wiki.main import ENV_FILE, load_env, workspaces_dir

# Un fichier modifié depuis moins longtemps que cela : le serveur écrit peut-être dans ce workspace.
RECENT_SECONDS = 30
BEFORE = "Avant la conversion"
AFTER = "Conversion au format commun des CRM et des cartes mentales"
AUTHOR = "conversion"
_EXAMPLE_LINES = 12


def server_activity(root: Path, workspace: str, now: float | None = None) -> str | None:
    """Pourquoi on croit que le serveur écrit dans ce workspace (fichier temporaire d'une écriture en cours, geste interrompu à
    terminer, fichier modifié à l'instant) ; None si rien ne le laisse penser."""
    wiki = root / workspace / "wiki"
    for folder, _, files in os.walk(wiki):
        if any(name.startswith(".") and name.endswith(".tmp") for name in files):
            return "une écriture est en cours (fichier temporaire)"
    if FileSystemWorkspaceRepository(root).pending_intents(workspace):
        return "un geste interrompu attend le lancement du wiki pour se terminer : le lancer une fois, puis l'arrêter"
    newest = max((p.stat().st_mtime for p in pages_of(wiki)), default=0.0)
    if (now or time.time()) - newest < RECENT_SECONDS:
        return f"un fichier a été modifié il y a moins de {RECENT_SECONDS} secondes"
    return None


def describe(plan: Plan) -> list[str]:
    """Le compte rendu : le nombre de fichiers par sorte, un exemple de chaque changement, les fichiers laissés."""
    if not plan.converted and not plan.unreadable:
        return ["Rien à convertir : ce workspace est déjà au nouveau format."]
    lines = []
    if plan.converted:
        counts = ", ".join(f"{n} {kind}" for kind, n in sorted(plan.counts().items()))
        lines.append(f"{len(plan.converted)} fichier(s) à convertir ({counts}) ; {plan.unchanged} déjà au nouveau format ou ordinaires.")
    shown = set()
    for item in plan.converted:
        for change in item.changes:
            if change in shown:
                continue
            shown.add(change)
            lines += [f"- {item.kind} {item.path} : {change}", *_example(item.before, item.after)]
    if plan.unreadable:
        lines.append(f"{len(plan.unreadable)} fichier(s) laissé(s) tel(s) quel(s), illisible(s) :")
        lines += [f"  {path} ({why})" for path, why in plan.unreadable]
    return lines


def _example(before: str, after: str) -> list[str]:
    diff = [line for line in difflib.unified_diff(before.split("\n"), after.split("\n"), lineterm="", n=0)
            if not line.startswith(("---", "+++", "@@"))]
    return [f"    {line}" for line in diff[:_EXAMPLE_LINES]]


def convert(root: Path, workspace: str, apply: bool, out=print) -> int:
    """Le compte rendu de la conversion d'un workspace (et la conversion si apply) ; 0 si tout va bien, 1 si elle est refusée."""
    wiki = root / workspace / "wiki"
    if not wiki.is_dir():
        out(f"Refusé : le workspace « {workspace} » n'existe pas.")
        return 1
    plan = plan_conversion(wiki)
    out(f"Workspace « {workspace} » :")
    for line in describe(plan):
        out(line)
    if not apply:
        if plan.converted:
            out("Essai à blanc : rien n'a été modifié. Pour convertir : relancer avec --appliquer (wiki arrêté).")
        return 0
    if not plan.converted:
        return 0
    if reason := server_activity(root, workspace):
        out(f"Refusé : {reason}. Arrêter le wiki puis relancer.")
        return 1
    history = GitHistory(root)
    history.record(workspace, AUTHOR, BEFORE)  # ce qui n'était pas encore enregistré : la conversion reste seule dans sa version
    for item in plan.converted:
        _write(wiki / item.path, item.after)
    history.record(workspace, AUTHOR, AFTER)
    out(f"{len(plan.converted)} fichier(s) converti(s), enregistrés en une version « {AFTER} ».")
    return 0


def _write(path: Path, text: str) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def main(argv: list[str] | None = None, root: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wiki-convertir", description="Convertit un workspace à l'ancien format des CRM au nouveau.")
    parser.add_argument("workspace", nargs="?", help="le workspace à convertir")
    parser.add_argument("--tous", action="store_true", help="tous les workspaces")
    parser.add_argument("--appliquer", action="store_true", help="convertit pour de bon (sans elle : essai à blanc)")
    args = parser.parse_args(argv)
    if bool(args.workspace) == args.tous:
        parser.error("donner un workspace, ou --tous")
    if root is None:
        load_env(ENV_FILE)
        root = workspaces_dir()
    names = [w.name for w in FileSystemWorkspaceRepository(root).list_workspaces()] if args.tous else [args.workspace]
    code = 0
    for name in names:
        code = max(code, convert(root, name, args.appliquer))
    return code


if __name__ == "__main__":
    sys.exit(main())

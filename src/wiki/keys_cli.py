"""Gestion des clés d'API (accès des IA, par exemple un GPT de ChatGPT) en ligne de commande.
Une clé ne donne accès qu'à un seul workspace.

    uv run wiki-cle creer <nom> --workspace <ws>   crée la clé (ou la remplace) et l'affiche une seule fois
    uv run wiki-cle supprimer <nom>                supprime la clé : l'accès est coupé aussitôt
    uv run wiki-cle lister                         liste les clés et leur workspace
"""

from __future__ import annotations

import argparse
import sys

from wiki.infrastructure.api_keys import FileApiKeys
from wiki.infrastructure.markdown_fs.repository import FileSystemWorkspaceRepository
from wiki.main import ENV_FILE, api_keys_file, load_env, workspaces_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wiki-cle", description="Gère les clés d'API qui donnent accès au wiki.")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("creer", help="crée la clé, ou la remplace")
    create.add_argument("nom")
    create.add_argument("--workspace", required=True, help="le seul workspace auquel la clé donne accès")
    commands.add_parser("supprimer", help="supprime la clé").add_argument("nom")
    commands.add_parser("lister", help="liste les clés et leur workspace")
    args = parser.parse_args(argv)

    load_env(ENV_FILE)
    keys = FileApiKeys(api_keys_file())

    if args.command == "lister":
        for key in keys.all():
            print(f"{key.name}\t{key.workspace}")
        return 0

    if args.command == "supprimer":
        if not keys.remove(args.nom):
            print(f"Aucune clé « {args.nom} ».", file=sys.stderr)
            return 1
        print(f"Clé « {args.nom} » supprimée : l'accès est coupé.")
        return 0

    # Nom exact exigé : la clé est comparée au nom du workspace à chaque requête.
    if args.workspace not in [w.name for w in FileSystemWorkspaceRepository(workspaces_dir()).list_workspaces()]:
        print(f"Refusé : le workspace « {args.workspace} » n'existe pas.", file=sys.stderr)
        return 1
    try:
        key = keys.create(args.nom, args.workspace)
    except ValueError as error:
        print(f"Refusé : {error}.", file=sys.stderr)
        return 1
    print(
        f"Clé « {args.nom} » créée pour le workspace « {args.workspace} ». "
        f"Copiez-la maintenant, elle ne sera plus jamais affichée :\n\n{key}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

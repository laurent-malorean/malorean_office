"""Gestion des clés d'API (accès des IA, par exemple ChatGPT par le serveur MCP) en ligne de commande.
Une clé ne donne accès qu'à ses workspaces ; le premier sert par défaut.

    uv run wiki-cle creer <nom> --workspace <ws> [--workspace <ws2>…]
                                                   crée la clé (ou la remplace) et l'affiche une seule fois
    uv run wiki-cle workspaces <nom> <ws> [<ws2>…]  change les workspaces de la clé, sans changer la clé
    uv run wiki-cle supprimer <nom>                supprime la clé : l'accès est coupé aussitôt
    uv run wiki-cle lister                         liste les clés et leurs workspaces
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
    create.add_argument(
        "--workspace", required=True, action="append", help="workspace auquel la clé donne accès (à répéter ; le premier par défaut)"
    )
    change = commands.add_parser("workspaces", help="change les workspaces de la clé, sans changer la clé")
    change.add_argument("nom")
    change.add_argument("workspace", nargs="+", help="les workspaces, le premier par défaut")
    commands.add_parser("supprimer", help="supprime la clé").add_argument("nom")
    commands.add_parser("lister", help="liste les clés et leurs workspaces")
    args = parser.parse_args(argv)

    load_env(ENV_FILE)
    keys = FileApiKeys(api_keys_file())

    if args.command == "lister":
        for key in keys.all():
            print(f"{key.name}\t{','.join(key.workspaces)}")
        return 0

    if args.command == "supprimer":
        if not keys.remove(args.nom):
            print(f"Aucune clé « {args.nom} ».", file=sys.stderr)
            return 1
        print(f"Clé « {args.nom} » supprimée : l'accès est coupé.")
        return 0

    # Nom exact exigé : la clé est comparée au nom du workspace à chaque requête.
    existing = [w.name for w in FileSystemWorkspaceRepository(workspaces_dir()).list_workspaces()]
    unknown = [w for w in args.workspace if w not in existing]
    if unknown:
        print(f"Refusé : le workspace « {unknown[0]} » n'existe pas.", file=sys.stderr)
        return 1
    listed = ", ".join(args.workspace)
    try:
        if args.command == "workspaces":
            if not keys.set_workspaces(args.nom, args.workspace):
                print(f"Aucune clé « {args.nom} ».", file=sys.stderr)
                return 1
            print(f"Clé « {args.nom} » : workspaces {listed} (le premier par défaut). La clé ne change pas.")
            return 0
        key = keys.create(args.nom, args.workspace)
    except ValueError as error:
        print(f"Refusé : {error}.", file=sys.stderr)
        return 1
    print(
        f"Clé « {args.nom} » créée pour les workspaces {listed} (le premier par défaut). "
        f"Copiez-la maintenant, elle ne sera plus jamais affichée :\n\n{key}\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

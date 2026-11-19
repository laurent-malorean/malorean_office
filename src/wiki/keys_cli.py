"""Gestion des clés d'API (accès des IA, par exemple un GPT de ChatGPT) en ligne de commande.

    uv run wiki-cle creer <nom>       crée la clé (ou la remplace) et l'affiche une seule fois
    uv run wiki-cle supprimer <nom>   supprime la clé : l'accès est coupé aussitôt
    uv run wiki-cle lister            liste les clés
"""

from __future__ import annotations

import argparse
import sys

from wiki.infrastructure.api_keys import FileApiKeys
from wiki.main import ENV_FILE, api_keys_file, load_env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wiki-cle", description="Gère les clés d'API qui donnent accès au wiki.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("creer", help="crée la clé, ou la remplace").add_argument("nom")
    commands.add_parser("supprimer", help="supprime la clé").add_argument("nom")
    commands.add_parser("lister", help="liste les clés")
    args = parser.parse_args(argv)

    load_env(ENV_FILE)
    keys = FileApiKeys(api_keys_file())

    if args.command == "lister":
        print("\n".join(keys.names()))
        return 0

    if args.command == "supprimer":
        if not keys.remove(args.nom):
            print(f"Aucune clé « {args.nom} ».", file=sys.stderr)
            return 1
        print(f"Clé « {args.nom} » supprimée : l'accès est coupé.")
        return 0

    try:
        key = keys.create(args.nom)
    except ValueError as error:
        print(f"Refusé : {error}.", file=sys.stderr)
        return 1
    print(f"Clé « {args.nom} » créée. Copiez-la maintenant, elle ne sera plus jamais affichée :\n\n{key}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

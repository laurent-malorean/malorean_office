"""Gestion des comptes en ligne de commande.

    uv run wiki-compte ajouter <login>     ajoute un compte, ou change son mot de passe
    uv run wiki-compte supprimer <login>   supprime un compte
    uv run wiki-compte lister              liste les comptes

Le mot de passe est demandé au clavier, sans être affiché, puis stocké sous forme d'empreinte.
"""

from __future__ import annotations

import argparse
import sys
from getpass import getpass

from wiki.infrastructure.accounts import FileAccounts
from wiki.main import ENV_FILE, accounts_file, load_env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wiki-compte", description="Gère les comptes qui peuvent se connecter au wiki.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ajouter", help="ajoute un compte, ou change son mot de passe").add_argument("login")
    commands.add_parser("supprimer", help="supprime un compte").add_argument("login")
    commands.add_parser("lister", help="liste les comptes")
    args = parser.parse_args(argv)

    load_env(ENV_FILE)
    path = accounts_file()
    accounts = FileAccounts(path)

    if args.command == "lister":
        print("\n".join(accounts.logins()))
        return 0

    if args.command == "supprimer":
        if not accounts.remove(args.login):
            print(f"Aucun compte « {args.login} ».", file=sys.stderr)
            return 1
        print(f"Compte « {args.login} » supprimé.")
        return 0

    password = getpass("Mot de passe : ")
    if getpass("Mot de passe (confirmation) : ") != password:
        print("Les deux mots de passe ne correspondent pas : rien n'a été changé.", file=sys.stderr)
        return 1
    try:
        existed = args.login in accounts.logins()
        accounts.save(args.login, password)
    except ValueError as error:
        print(f"Refusé : {error}.", file=sys.stderr)
        return 1
    print(f"Compte « {args.login} » {'mis à jour' if existed else 'ajouté'} dans {path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

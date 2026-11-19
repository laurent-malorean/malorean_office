# Connexion au wiki

Le wiki est réservé aux comptes déclarés. Sans connexion, l'API refuse tout accès.

## Créer un compte

L'environnement virtuel doit d'abord être rempli (voir [installation.md](installation.md)). Puis, à la racine du projet :

```sh
uv run wiki-compte ajouter laurent
```

Le mot de passe est demandé deux fois, sans s'afficher. Relancer la même commande sur un compte existant change son mot de passe.

## Autres commandes

```sh
uv run wiki-compte lister              # liste les comptes
uv run wiki-compte supprimer laurent   # supprime un compte
```

## Où sont rangées les informations

| Quoi | Où | Dans git ? |
|---|---|---|
| Comptes : login et empreinte du mot de passe (jamais le mot de passe lui-même) | `_SECRET/comptes.txt` | non |
| Sessions fermées par une déconnexion, jusqu'à leur expiration | `_SECRET/sessions-revoquees.txt` | non |
| Clé qui signe les sessions, créée automatiquement au premier lancement | `.env` (`WIKI_SECRET_KEY`) | non |

- Un compte voit tous les workspaces.
- Une connexion dure 12 heures.
- Se déconnecter ferme la session aussitôt, y compris pour une copie du cookie. Supprimer un compte ou changer son mot de passe ferme toutes ses sessions aussitôt.
- Changer la clé dans `.env` (ou la supprimer : une nouvelle est créée au lancement suivant) déconnecte tout le monde.
- Après 5 essais de mot de passe ratés depuis une même adresse, les essais sont refusés pendant 5 minutes.

## Mise en ligne

Le site doit alors être servi en HTTPS, avec dans `.env` :

```sh
WIKI_SECURE_COOKIES=1
```

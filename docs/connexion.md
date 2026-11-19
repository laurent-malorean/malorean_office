# Connexion au wiki

Le wiki est réservé aux comptes déclarés. Sans connexion, l'API refuse tout accès.

## Créer un compte

L'environnement virtuel doit d'abord être rempli (voir [installation.md](installation.md)). Puis, à la racine du projet :

```sh
uv run wiki-compte ajouter laurent
```

Le mot de passe est demandé deux fois, sans s'afficher. Il doit faire **au moins 12 caractères** (le wiki est publié sur internet : c'est sa longueur qui le protège des essais en masse). Les mots de passe existants restent valables ; changer un mot de passe plus court se fait avec la même commande. Relancer la même commande sur un compte existant change son mot de passe.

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
- Les essais de mot de passe sont limités sur 5 minutes : 5 depuis une même adresse (en IPv6, un même bloc /64, celui d'un abonnement internet), 10 sur un même compte quelle que soit l'adresse. Au-delà, ils sont refusés jusqu'à ce que les plus anciens aient 5 minutes. Les essais envoyés en même temps comptent tous. Une connexion réussie efface les essais de son adresse et de son compte.
- Chaque essai refusé ou bloqué est écrit dans le journal du wiki, avec l'heure, le login et l'adresse : `2026-10-23 14:02:11 WARNING connexion refusée : login 'laurent' depuis 203.0.113.7`.
- Un compte attaqué peut donc être bloqué quelques minutes pour son propriétaire aussi ; les sessions déjà ouvertes ne sont pas touchées.

## Mise en ligne

Le site doit alors être servi en HTTPS, avec dans `.env` :

```sh
WIKI_SECURE_COOKIES=1
```

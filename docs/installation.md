# Installer et lancer le wiki

Le projet est géré par **uv**, qui s'occupe de Python, de l'environnement virtuel (`.venv/`) et des dépendances.

## 1. Installer uv (une seule fois)

```sh
brew install uv
```

(Sans Homebrew : `curl -LsSf https://astral.sh/uv/install.sh | sh`.)

## 2. Remplir l'environnement virtuel

À la racine du projet :

```sh
uv sync
```

Cette commande crée `.venv/` si besoin, avec Python 3.13 (téléchargé par uv s'il n'est pas installé sur la machine). Elle y installe ensuite les dépendances du wiki et celles des tests, aux versions exactes fixées dans `uv.lock`.

La relancer après chaque `git pull` qui modifie les dépendances. C'est sans risque : si tout est déjà à jour, elle ne fait rien. `uv run …` vérifie d'ailleurs l'environnement avant chaque commande et le complète si nécessaire.

Pour installer uniquement ce qu'il faut pour faire tourner le wiki, sans les outils de test :

```sh
uv sync --no-dev
```

## 3. Créer un compte

```sh
uv run wiki-compte ajouter laurent
```

Voir [connexion.md](connexion.md).

## 4. Lancer le wiki

```sh
uv run wiki
```

Le wiki est ensuite sur http://127.0.0.1:8090.

Pour développer, avec un rechargement automatique à chaque modification du code :

```sh
uv run uvicorn wiki.main:build_app --factory --reload --reload-dir src --port 8090
```

## Tests

Une seule fois, installer le navigateur utilisé par les tests :

```sh
uv run playwright install chromium
```

Puis :

```sh
uv run pytest                      # tous les tests
uv run pytest -m "not navigateur"  # sans les tests dans le navigateur (plus rapide)
```

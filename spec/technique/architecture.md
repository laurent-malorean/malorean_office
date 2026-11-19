# Architecture technique — V1 lecture seule

Référence fonctionnelle : `spec/spec-fonctionnelles.md`.

## Périmètre V1

- Lecture seule : consulter les workspaces, les pages, le fil d'Ariane, les enfants, la recherche.
- Les workspaces de test sont écrits à la main en Markdown.
- Headless : l'API est le seul point d'entrée ; le front web est un client de l'API comme un autre.

## Méthode et extension

- Périmètre de chaque étape : `spec/etapes.md`.
- TDD, couche par couche (domaine → persistance → cas d'usage → API → front).
- Markdown non reconnu : bloc de niveau supérieur rendu comme paragraphe en texte brut (source d'origine) ; élément en ligne non reconnu rendu par son texte.

Extension prévue : un nouveau type de bloc = un type dans `domain`, une règle de parsing dans `infrastructure`, un renderer dans `web`. Une nouvelle mise en forme en ligne = une nouvelle marque sur les segments de texte.

## Environnement

- Python 3.13, environnement géré par **uv** (venv + lockfile).
- Serveur sur le port **8090**.
- Lancement : `uv run wiki` (serveur web Python uvicorn). Pas de Docker.
- Variables d'environnement : `WIKI_WORKSPACES` (racine des workspaces), `WIKI_HOST` (127.0.0.1 par défaut).

## Couches

```
src/wiki/
  domain/          modèle pur (Workspace, Page, Bloc, fil d'Ariane, liens) — aucune I/O
  application/     cas d'usage + ports (interfaces) implémentés par l'infrastructure
  infrastructure/
    markdown_fs/   adaptateur : fichiers .md → objets du domaine
  api/             FastAPI, HTTP/JSON, appelle uniquement les cas d'usage
web/               front statique (HTML/JS sans build), consomme l'API
workspaces/        données (chemin racine configurable)
```

Règle de dépendance : `api → application → domain` ; `infrastructure` implémente les ports d'`application`. Le domaine ne connaît ni fichiers, ni HTTP, ni pydantic (dataclasses uniquement).

## Stockage sur disque

```
workspaces/
  exemple1/                   ← un workspace = un sous-dossier de la racine
    accueil.md                ← page principale = seul .md à la racine du workspace
    accueil/                  ← enfants de accueil.md
      architecture.md
      architecture/
        api.md
      glossaire-metier.md
```

- Règle unique : les enfants de `x.md` sont dans le dossier `x/` à côté.
- Nom de fichier en kebab-case, dérivé du titre, figé à la création.
- Titre dans le front matter YAML (`title:`). Absent → repli sur le nom du fichier.
- Identifiant d'une page : chemin relatif au workspace, sans `.md` (ex. `accueil/architecture`).
- Liens entre pages : liens Markdown relatifs ordinaires (`[API](architecture/api.md)`), résolus depuis le dossier du fichier courant. Stables car une page ne se déplace pas.
- Callouts au format Obsidian : `> [!type] Titre facultatif`.
- Ignorés : fichiers non `.md`, dossiers cachés, dossier `x/` sans `x.md`.
- Workspace invalide (zéro ou plusieurs `.md` à sa racine) : signalé en erreur, non servi.
- Plus tard (écriture) : corbeille = `.trash/` par workspace.

## Fraîcheur

- Les fichiers sont la seule source de vérité. Aucun cache : chaque requête relit le disque.
- Recherche V1 : parcours des fichiers à chaque recherche. Si un index (SQLite FTS5) devient nécessaire, il sera invalidé sur la date de modification des fichiers.

## API (ébauche)

| Méthode | Route | Retour |
|---|---|---|
| GET | `/api/workspaces` | liste des workspaces |
| GET | `/api/workspaces/{ws}` | workspace + identifiant de la page principale |
| GET | `/api/workspaces/{ws}/pages/{page_id:path}` | titre, blocs, Markdown brut, fil d'Ariane, enfants |
| GET | `/api/workspaces/{ws}/search?q=` | pages correspondantes |

## Librairies

| Besoin | Choix |
|---|---|
| API | FastAPI + uvicorn |
| Contrats API | pydantic (couche `api` uniquement) |
| Parsing Markdown → blocs | markdown-it-py + mdit-py-plugins (front matter, tasklists, strikethrough) ; callouts détectés sur les citations |
| Front matter | PyYAML |
| Tests | pytest |

## Écritures concurrentes (hors V1)

Concurrence optimiste : chaque page lue porte une empreinte de version (ETag) ; une écriture avec une empreinte périmée est refusée (409). Pas de verrou.

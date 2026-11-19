# Migrer une instance en production

Procédure pour passer une instance déjà en service (malorean) à une nouvelle version du wiki, en particulier quand la nouvelle version **change le modèle** : format des pages, des propriétés, de la corbeille, des clés d'API…

> À chaque version qui change le format des données, ajouter une entrée au **journal des migrations** (en bas de ce document), dans le même commit que le changement.

## Ce que la production garde

Tout est dans le dossier du wiki sur la machine (`~/wiki` sur malorean) :

| Emplacement | Contenu | Si on le perd |
|---|---|---|
| `workspaces/<ws>/` | les pages (`.md` avec leur en-tête), leurs dossiers de sous-pages et pièces jointes | **tout le contenu** |
| `workspaces/<ws>/.corbeille/` | les pages mises à la corbeille | les pages restaurables |
| `workspaces/<ws>/.git/` | l'historique des versions du workspace | l'historique |
| `workspaces/.resumes-des-pages.json` | résumés des pages, pour un démarrage rapide | rien : il est reconstruit (démarrage plus lent une fois) |
| `_SECRET/comptes.txt` | comptes (mots de passe chiffrés) | les connexions : recréer les comptes |
| `_SECRET/cles-api.txt` | clés d'API (nom, workspaces, empreinte) | l'accès des IA : recréer les clés, reconfigurer ChatGPT |
| `_SECRET/sessions-revoquees.txt` | sessions fermées | rien de grave |
| `.env` | réglages et clé de signature des sessions | les réglages ; tout le monde doit se reconnecter |

Le code (`src/`, `web/`, `pyproject.toml`, `uv.lock`) vient du dépôt : il se recopie, il ne se sauvegarde pas.

## Procédure

### 1. Avant : lire ce que la version change

Dans le **journal des migrations** ci-dessous, lire les entrées entre la version en production et la nouvelle. Sans entrée, la mise à jour est une mise à jour simple (étapes 3, 4, 6 et 7).

Pour connaître la version en production : noter le dernier commit déployé (sur le Mac, `git log --oneline -1` au moment du déploiement).

### 2. Arrêter le wiki et sauvegarder les données

Sur malorean, dans la session tmux du wiki (`tmux attach -t wiki`) : Ctrl+C. S'il ne s'arrête pas : `pkill -f "bin/wiki"`.

Puis sauvegarder, wiki arrêté (aucune page ne change pendant la copie) :

```sh
cd ~
tar czf wiki-sauvegarde-$(date +%Y%m%d-%H%M).tgz -C ~/wiki workspaces _SECRET .env
```

Et la copier hors de la machine, depuis le Mac :

```sh
scp lde@malorean.local:~/wiki-sauvegarde-*.tgz ~/Sauvegardes/
```

Vérifier que l'archive se lit : `tar tzf wiki-sauvegarde-….tgz | head`.

### 3. Copier le nouveau code

Depuis le Mac, dans le dossier du projet, **sans les données** :

```sh
rsync -a src web pyproject.toml uv.lock lde@malorean.local:~/wiki/
```

Ne jamais copier `workspaces/`, `_SECRET/` ni `.env` : ils écraseraient ceux de la production.

### 4. Mettre à jour les dépendances

Sur malorean :

```sh
cd ~/wiki
uv sync --no-dev
```

### 5. Migrer les données (seulement si le journal le demande)

Une version qui change le format des données fournit une **commande de migration**, décrite dans son entrée du journal. Règles de ces commandes :

- elles se lancent **wiki arrêté** ;
- elles proposent un **essai à blanc** qui liste ce qui changerait sans rien écrire : le lancer d'abord ;
- elles peuvent être relancées sans dommage (une donnée déjà migrée n'est pas retouchée) ;
- les pages modifiées par la migration entrent dans l'historique de chaque workspace à la prochaine version enregistrée.

Si la migration change le contenu des résumés de pages, supprimer `workspaces/.resumes-des-pages.json` n'est pas nécessaire : un fichier d'un autre format est ignoré et reconstruit.

### 6. Redémarrer et vérifier

Dans la session tmux :

```sh
cd ~/wiki
uv run --no-dev wiki
```

Puis vérifier :

1. Le wiki s'ouvre (https://malorean.tail698110.ts.net), la connexion marche, quelques pages s'affichent correctement, dont une avec propriétés et une avec pièce jointe.
2. La corbeille s'affiche.
3. Les clés d'API sont lues : `uv run wiki-cle lister`.
4. Le serveur MCP répond, depuis le Mac :
   ```sh
   curl -s -X POST https://malorean.tail698110.ts.net/api/mcp \
     -H "Authorization: Bearer <clé>" -H 'Content-Type: application/json' \
     -H 'Accept: application/json, text/event-stream' \
     -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"list_workspaces","arguments":{}}}'
   ```

### 7. Prévenir les IA

Si la version change les outils ou leurs paramètres (voir `docs/mcp.md` et le journal) :

- ChatGPT (plugin MCP) : chatgpt.com/plugins → le plugin → **Actualiser** ;
- GPT personnalisé : réimporter le schéma `https://malorean.tail698110.ts.net/api/gpt/openapi.json` ;
- autres IA branchées par l'API : leur redonner le schéma.

### En cas de problème : revenir en arrière

1. Arrêter le wiki.
2. Remettre les données de la sauvegarde :
   ```sh
   cd ~/wiki
   mv workspaces workspaces.echec-$(date +%Y%m%d-%H%M)
   tar xzf ~/wiki-sauvegarde-….tgz -C ~/wiki
   ```
3. Remettre l'ancien code : sur le Mac, `git checkout <ancien commit>`, recopier le code (étape 3), puis revenir sur la branche (`git checkout main`).
4. `uv sync --no-dev`, redémarrer, vérifier (étape 6).

Les données remises sont celles du moment de la sauvegarde : ce qui a été écrit après est dans `workspaces.echec-…`.

## Journal des migrations

Une entrée par version qui change le format des données ou le comportement attendu par les IA, la plus récente en haut :

```markdown
### <date> — <commit> — <titre court>

- Ce qui change : …
- Migration des données : aucune | `uv run <commande> --essai` puis `uv run <commande>`
- Compatible avec les données de l'ancienne version : oui | non
- IA à prévenir : non | actualiser le plugin, réimporter le schéma
```

### 2026-10-23 — 32e6492 — Workspaces indépendants pour les IA

- Ce qui change : chaque outil MCP et chaque action GPT exige le workspace (sauf la liste des workspaces) ; plus de workspace par défaut, plus de recherche à travers les workspaces.
- Migration des données : aucune.
- Compatible avec les données de l'ancienne version : oui.
- IA à prévenir : oui, actualiser le plugin ChatGPT et réimporter le schéma du GPT.

### 2026-10-15 — f187c67 — Une clé d'API, plusieurs workspaces

- Ce qui change : une ligne de `_SECRET/cles-api.txt` peut lister plusieurs workspaces (`nom:ws1,ws2:empreinte`).
- Migration des données : aucune ; les lignes à un seul workspace restent valables.
- Compatible avec les données de l'ancienne version : oui. Attention, l'ancien code refuse une ligne à plusieurs workspaces : déployer le code avant d'ajouter des workspaces à une clé.
- IA à prévenir : actualiser le plugin ChatGPT (outil `list_workspaces`).

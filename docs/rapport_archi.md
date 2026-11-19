# Rapport d'architecture — 28 octobre 2026

Remplace le rapport du 23 octobre. Périmètre : tout le projet (serveur `src/wiki`, interface `web/`, tests, documentation, exploitation), hors données des workspaces et `_SECRET/`.
Cible de charge retenue : **5 utilisateurs simultanés au plus, jusqu'à 100 000 pages par workspace**.

Gravité :
- **Sévère** : perte de données, faille, ou cible de charge impossible à tenir.
- **Majeur** : rend chaque évolution coûteuse, ou la cible tenue de justesse seulement.
- **Modéré** : dette localisée.
- **Mineur** : confort ou cohérence.

Sources des constats :
- le code du dépôt, lu ;
- les tests exécutés (hors navigateur, navigateur, JavaScript, charge) ;
- les contrôles d'architecture du pré-commit (`tests/test_architecture.py`, `ruff`) ;
- des mesures sur une copie synthétique, sur Mac.

Ce rapport est daté : le code a changé depuis le 23 octobre (voir « Constats du 23 octobre : état »). On le refait plutôt que de le croire.

---

## Mesures

| Mesure | Valeur |
|---|---|
| Code serveur | 10 252 lignes Python, 83 fichiers (domaine 1 261, application 2 380, API 3 195, infrastructure 3 073) |
| Interface | 5 531 lignes JS (46 modules) + 1 009 lignes CSS (un seul fichier) |
| Tests hors navigateur | 1 054 réussis, 7 ignorés, 47 s avec la couverture (Mac) |
| Tests navigateur (Playwright) | 192 réussis, 104 s |
| Tests JavaScript sans navigateur (`node --test`) | 84 réussis, 12 fichiers |
| Couverture du serveur (tests hors navigateur) | 97 % des instructions (5 961, dont 161 non couvertes) ; point faible : `web_browser.py` à 25 % |
| Sens des dépendances | respecté, **vérifié à chaque commit** : le domaine n'importe que le domaine ; l'application que l'application et le domaine ; l'API jamais l'infrastructure |
| Domaine et application | n'importent que la bibliothèque standard (vérifié à chaque commit) |
| Ports | 24 `Protocol` ; `WorkspaceRepository` n'est que la composition de 12 rôles ; le plus gros, `PageStore`, a 16 méthodes |
| Fonctions | 831 ; la plus longue fait 56 lignes ; 11 dépassent 40 lignes ; aucune au-dessus de 60, de 10 en complexité, ni de 6 paramètres (hors 3 exceptions écrites, voir M1) |
| Fichiers source | aucun au-dessus de 600 lignes ; 6 entre 400 et 600 (voir Mo1) |
| Erreurs avalées en silence | 0 : les 10 `except` larges relèvent l'erreur, la journalisent ou portent leur raison |
| Pré-commit sur cette machine | analyse du code + tests rapides + tests navigateur : environ 2 minutes |

### Charge : workspace synthétique, mesuré sur Mac (`uv run pytest -m charge`)

| Opération | 10 000 pages | 100 000 pages | Maximum visé |
|---|---|---|---|
| Première lecture de toutes les pages (au lancement) | 3,2 s | 37,3 s | — |
| Recherche dans le contenu | 0,17 s | 1,98 s | 2,0 s |
| Choix d'une page par son titre | 0,17 s | 1,61 s | 2,0 s |
| Pages qui pointent ici | 0,21 s | 1,63 s | 2,0 s |
| Branche de la barre latérale | 0,02 s | 0,02 s | 0,2 s |
| Ouvrir une page / modifier un bloc | < 0,01 s | < 0,01 s | 0,2 s |
| Déplacer une page de 50 sous-pages | 0,19 s | **2,45 s, dépassé** | 2,0 s |
| Mémoire maximale du processus | 202 Mo | 582 Mo | — |

Le 23 octobre, à 100 000 pages, recherche, choix de page et rétroliens prenaient chacun environ 30 s.

---

## Constats du 23 octobre : état

| Constat du 23 octobre | État | Ce qui l'a réglé, ou ce qui reste |
|---|---|---|
| S1. 30 s par recherche, rétrolien ou choix de page à 100 000 pages | **Réglé en grande partie** | Index persistants par besoin (titres, liens, texte) dans `<workspace>/.index/`, relus seulement pour les pages modifiées. Reste : voir M2 |
| S2. La migration au démarrage cache le contenu d'un workspace | **Réglé** | `layout.py` ne range plus un workspace qui a déjà un dossier `wiki/` sans `wiki.md` ; testé (`test_layout_migration.py`) |
| S4. Carte mentale et Kanban : plus rien d'enregistré après une erreur réseau | **Réglé** | File d'enregistrement commune (`save-queue.js`) |
| S5. Commentaires Kanban signés par n'importe qui | **Réglé** | Le serveur signe et date les nouveaux commentaires, et refuse de toucher à ceux d'autrui (`sign_comments`) |
| S6 et M8. Conflit d'édition : texte perdu, six politiques | **Réglé** | `rebase-edit.js` (blocs), `merge-board.js` (Kanban), rejeu (carte), `api-client.js` commun ; politique décrite dans `spec/technique/architecture.md` |
| M1. Port `WorkspaceRepository` obèse | **Réglé** | 24 ports par rôle ; un cas d'usage n'appelle que les rôles dont il a besoin |
| M2. Dépôt fichier : une classe à tout faire | **Réglé en partie** | `repository.py` : 34 lignes, 19 modules dans `markdown_fs/`. Reste : le verrou d'écriture unique (M2 ci-dessous) |
| M3. Deux adaptateurs IA écrits deux fois | **Réglé** | L'API GPT n'existe plus ; seul le serveur MCP sert les IA |
| M4. `create_app` de 376 lignes | **Réglé** | Connexion (`login.py`), en-têtes (`security_headers.py`), vie de l'application (`lifecycle.py`), routes par sujet ; plus longue fonction : 56 lignes |
| M5. Ajouter un type de page touche dix endroits | **Réglé en grande partie** | Registre `PageType` (`page_types.py`) ; `ai_mindmaps.py` ne fait plus que mettre en forme |
| M6. Interface : trois fonctions géantes, aucun test JS | **Réglé en grande partie** | 84 tests `node --test` ; `app.js` découpé (1 083 → 405 lignes). Reste : `block-editor.js` et `mindmap.js` entre 400 et 450 lignes |
| M7. Arborescence qui ne tient pas la charge | **Réglé** | Une branche à la fois (`sidebar-tree.js`, route `branch`) ; 0,02 s à 100 000 pages |
| Mo1. Documentation qui contredit le code | **Réglé en partie** | `spec/technique/architecture.md` à jour ; reste : voir Mo3 |
| Mo2. Faux dépôt non tenu par des tests de contrat | **Réglé** | `tests/contract/` joue les mêmes tests sur le faux et sur le vrai |
| Mo3. Gestes sur plusieurs fichiers non atomiques | **Réglé** | Journal des gestes (`intents.py`) pour le CRM, journal du déplacement (`moves.py`), création d'un tableau en une écriture |
| Mo4. `use_cases.py` fourre-tout (914 lignes) | **Réglé** | Un module par sujet dans `application/` (13 fichiers, le plus gros : 531 lignes) |
| Mo5. Listes de référence en plusieurs copies | **Réglé en partie** | Route `/api/config` (couleurs, types de callout) ; non revérifié : les autres copies citées |
| Mo6. Historique : attribution approximative | **Réglé** | Les écritures du wiki signalent elles-mêmes leur auteur (`RecordedWrites`) |
| Mo7. Aucun outillage qualité | **Réglé** | Pré-commit : `ruff` (noms inutilisés, complexité, branches, paramètres), tests rapides, test d'architecture |
| Mo8. Fragilités de l'interface | **Réglé en partie** | Course à la navigation corrigée ; le direct se rebranche et dit « session expirée ». Non revérifié : brouillons Kanban écrasés |
| Mo9. Aucune politique de sécurité de contenu | **Réglé** | `Content-Security-Policy` et autres en-têtes ; écriture venue d'un autre site refusée (`cross_site`) |
| Mi5. Date des commentaires Kanban prise sur le navigateur | **Réglé** | Datée par le wiki, avec l'horloge du serveur |
| Mi1, Mi2, Mi3, Mi4, Mi6 | **Ouverts** | Voir « Mineur » |

---

## Constats ouverts

### Majeur

#### M1. Trois exceptions écrites aux limites du code
- Constat :
  - `create_app` a 12 paramètres : c'est l'assemblage, tous facultatifs sauf deux ;
  - `add_crm_action` et `update_crm_action` (outils MCP) ont 9 paramètres : ce sont les champs que l'IA lit.
- Impact : assumé et marqué `noqa: PLR0913` avec sa raison ; à relire si les paramètres de `create_app` continuent de croître.
- Piste : regrouper les réglages de `create_app` dans un objet de configuration lu par `main.py`.
- Effort : **S**.

#### M2. Un seul verrou d'écriture pour tous les workspaces
- Constat : `FileSystemWorkspaceRepository` crée **un** `threading.Lock` (`files.py:93`), pris par chaque écriture et par le déplacement d'une page (`moves.py:27`, `moves.py:46`), pour tous les workspaces.
- Impact :
  - le déplacement d'une page de 50 sous-pages tient le verrou 2,45 s à 100 000 pages : **toutes les écritures de tous les workspaces attendent**, y compris celles d'un petit workspace ;
  - cela contredit la directive « workspaces indépendants » (`directive.md`) ;
  - ce même déplacement dépasse son maximum visé (2,0 s) à 100 000 pages ; la recherche (1,98 s) et les rétroliens (1,63 s) sont tout près du leur.
- Piste :
  1. Un verrou par workspace (la mémoire l'est déjà : `WorkspaceMemory`).
  2. Pour le déplacement : interroger l'index des liens plutôt que parcourir, et ne pas tenir le verrou pendant la réécriture des liens.
  3. Un test de charge avec deux workspaces : une écriture dans l'un n'attend pas le déplacement de l'autre.
- Effort : **M**.

### Modéré

#### Mo1. Six fichiers entre 400 et 600 lignes
- Constat : `application/crm.py` (531), `api/schemas.py` (484), `application/ports.py` (441), `domain/model.py` (438), `web/block-editor.js` (435), `web/mindmap.js` (423). La cible est de 400, la limite contrôlée de 600.
- Piste : les découper quand on y touche (`crm.py` : fiches / actions ; `schemas.py` : un module par sujet comme les routes).
- Effort : **S** chacun.

#### Mo2. Des routes lisent encore le dépôt directement
- Constat : `download` (`api/pages.py`) appelle `repository.read_file`, et la route des pièces jointes `repository.attachment_file` (`api/attachments.py`) ; la vie de l'application appelle `prepare` et `save_indexes` (`api/lifecycle.py`).
- Impact : le contrôle d'architecture ne le voit pas (un port n'est pas une couche) ; la règle « l'API n'appelle que des cas d'usage » (`spec/code.md`, § 2) n'est tenue qu'à la lecture.
- Piste : un cas d'usage par lecture (`DownloadPage`, `OpenAttachment`), et un test qui interdit à une route d'appeler `repository.` hors du cycle de vie.
- Effort : **S**.

#### Mo3. Documentation : un dossier en double, une règle de mise à jour incomplète
- Constat :
  - un dossier vide `spec/technique ` (avec une espace à la fin) traîne à côté de `spec/technique` ;
  - `directive.md` n'impose la mise à jour dans le même commit que pour `docs/mcp.md` et `docs/migration.md` ; la spécification technique n'y figure que dans `spec/code.md` (§ 9).
- Piste : supprimer le dossier en double ; ajouter `spec/technique/architecture.md` à `directive.md`.
- Effort : **S**.

#### Mo4. Suppression et déplacement sans version
- Constat : `DELETE …/pages/{page}` et `POST …/move/{page}` ne portent pas la version lue (`MoveIn` n'a que `parent`) : ils s'appliquent à l'état du moment, même si la page a changé ailleurs.
- Impact : on peut supprimer ou déplacer une page modifiée entre-temps sans l'avoir vue.
- Piste : exiger la version, comme toute autre écriture (`api-client.js` la porte déjà).
- Effort : **S**.

#### Mo5. Première lecture de 37 s à 100 000 pages
- Constat : au lancement, la lecture d'avance relit toutes les pages (37,3 s à 100 000 pages, 3,2 s à 10 000) ; la mémoire monte à 582 Mo.
- Impact : sur un petit serveur, le premier affichage d'un très gros workspace est lent tant que les index ne sont pas prêts. Sans effet à 10 000 pages.
- Piste : mesurer sur la machine de production ; au besoin, des index à jour dès l'écriture (déjà gardés d'un lancement à l'autre).
- Effort : **M**.

### Mineur

- **Mi1.** Les écritures « atomiques » (`_write_atomically`, comptes, clés) ne font pas de `fsync` avant `os.replace`.
- **Mi2.** `pyproject.toml` a gardé `description = "Add your description here"`.
- **Mi3.** Le front mélange `confirm()` natif (7 appels, dans `app.js`, `block-edits.js`, `properties.js`, `source-editor.js`) et `confirmDialog` (5 appels). Le CSS est un seul fichier de 1 009 lignes.
- **Mi4.** Le contrat de l'API n'est pas décrit côté front (aucun typedef JSDoc) ; pour connaître la forme d'une page, il faut lire `api/schemas.py`.
- **Mi6.** La limitation des essais de connexion (`LoginThrottle`) est en mémoire : elle est remise à zéro à chaque redémarrage.
- **Mi7.** `web_browser.py` (import des pages construites en JavaScript) n'est couvert qu'à 25 %.
- **Mi8.** Les cas d'usage prennent l'horloge de la machine par défaut (`application/clock.py`) : choix assumé, qui évite d'injecter l'horloge dans une vingtaine d'appels, mais `main.py` ne la fixe pas.

---

## Points forts à préserver

- **Architecture hexagonale réelle et gardée** : le sens des dépendances est vérifié à chaque commit, le domaine est pur (dataclasses figées, aucune entrée/sortie), les ports sont des `Protocol` par rôle, les adaptateurs sont injectés depuis `main.py`.
- **TDD effectif** : 1 054 + 192 + 84 tests, 97 % de couverture du serveur, des contrôles automatiques (couches, erreurs avalées, longueur et complexité des fonctions, taille des fichiers).
- **Concurrence optimiste** : la version est une empreinte du fichier, vérifiée sous verrou à chaque écriture ; l'interface refait l'opération sur la nouvelle version au lieu de perdre la saisie.
- **Un geste = une version** : les gestes sur plusieurs fichiers sont journalisés et terminés au lancement suivant s'ils sont interrompus.
- **Sécurité soignée** :
  - téléchargements protégés contre l'accès au réseau local (adresse vérifiée puis épinglée, redirections revérifiées) ;
  - pièces jointes servies en `sandbox` ;
  - scrypt et comparaisons à temps constant ;
  - sessions révocables ;
  - en-têtes de sécurité, écriture venue d'un autre site refusée ;
  - aucun `innerHTML` alimenté par du contenu.
- **Lisible par une IA** : une ontologie (`docs/ontology.md`), un guide de qualité (`spec/code.md`), des docstrings en français qui expliquent l'intention. Le Markdown reste le seul format de vérité, compatible Obsidian.

---

## Ordre de traitement proposé

| # | Problème | Effort |
|---|---|---|
| 1 | M2 : un verrou d'écriture par workspace, et un déplacement qui ne parcourt plus tout | M |
| 2 | Mo4 : version exigée pour la suppression et le déplacement | S |
| 3 | Mo2 : un cas d'usage pour le téléchargement et les pièces jointes, et le test qui l'impose | S |
| 4 | Mo3 : dossier en double supprimé, spécification technique dans la directive | S |
| 5 | Mo1 : découper les six fichiers entre 400 et 600 lignes, quand on y touche | S chacun |
| 6 | M1 : configuration de `create_app` regroupée | S |
| 7 | Mo5 : mesurer la première lecture sur la machine de production | M |
| 8 | Mi1 à Mi8 | S |

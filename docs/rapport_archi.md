# Rapport d'architecture — 23 octobre 2026

Périmètre : tout le projet (serveur `src/wiki`, interface `web/`, tests, documentation, exploitation), hors données des workspaces et `_SECRET/`.
Cible de charge retenue : **5 utilisateurs simultanés au plus, jusqu'à 100 000 pages par workspace**.

Gravité :
- **Sévère** : perte de données, faille, ou cible de charge impossible à tenir.
- **Majeur** : rend chaque évolution coûteuse.
- **Modéré** : dette localisée.
- **Mineur** : confort ou cohérence.

Effort : **S** (moins d'une journée), **M** (quelques jours), **L** (plus d'une semaine).

Sources des constats :
- le code du dépôt, lu ;
- les tests hors navigateur, exécutés ;
- des mesures sur une copie synthétique, sur Mac ;
- deux reproductions dans un dossier temporaire.

---

## Mesures

| Mesure | Valeur |
|---|---|
| Code serveur | 7 847 lignes Python (49 fichiers) |
| Interface | 3 665 lignes JS (14 modules) + 901 lignes CSS |
| Tests hors navigateur | 847 tests, tous verts, 33 s (Mac) |
| Tests navigateur (Playwright) | 134 tests, **non lancés** : ils démarrent un serveur pendant le test de sécurité en cours |
| Couverture du serveur (tests hors navigateur) | 97 % des instructions (4 564, dont 142 non couvertes) ; seul point faible : `web_browser.py` à 25 % |
| Sens des dépendances | respecté : `domain` n'importe que `domain` ; `application` n'importe que `domain` et `application` ; `infrastructure` n'importe jamais `api` |
| Port `WorkspaceRepository` | 36 méthodes |
| `application/use_cases.py` | 914 lignes, 45 classes |
| `api/app.py` `create_app` | une seule fonction de 376 lignes, 32 routes |
| Outils IA | 22 outils MCP et 22 routes GPT, qui exposent les mêmes opérations |
| Tests JS unitaires | aucun |

### Charge : workspace synthétique de 102 051 pages

Mesuré sur Mac (399 Mo, 2 054 dossiers, 4 niveaux), en appelant directement le dépôt et les cas d'usage, sans serveur.

| Opération | Durée | Mémoire max. du processus |
|---|---|---|
| Résumé de toutes les pages (`outline`), 1er appel | 30,7 s | 203 Mo |
| Même appel, 2e fois | 30,5 s | 376 Mo |
| Recherche plein texte (`SearchPages`) | 29,9 s | 432 Mo |
| Recherche par titre (`FindPages`, choix d'une page pour un lien ou un déplacement) | 29,9 s | 432 Mo |
| Pages qui pointent ici (`GetBacklinks`) | 29,0 s | 432 Mo |
| Arborescence complète | 29,4 s | 432 Mo |
| Arborescence repliée (`open=` accueil) | 0,02 s | — |
| Ouvrir une page / modifier un bloc | < 0,01 s | — |
| Même `outline` avec un cache de 200 000 entrées, 2e appel | **1,33 s** | — |
| Déplacer une page de 50 sous-pages (cache chaud) | 5,4 s, avec le verrou d'écriture tenu tout ce temps | — |

---

## Sévère

### S1. À 100 000 pages, recherche, rétroliens, choix de page et déplacement prennent 30 s par appel
- Constat : `outline()` parcourt tout le workspace à chaque appel. Le cache des résumés est plafonné à 5 000 pages (`_MAX_CACHED_PAGES`, `infrastructure/markdown_fs/repository.py:56`). Au-delà, il ne sert plus : chaque appel relit et réanalyse les ~100 000 fichiers.
  - Mesure : 30,5 s au 2e appel, contre 1,33 s avec un cache assez grand.
  - Le fichier des résumés (`.resumes-des-pages.json`) n'en garde lui aussi que 5 000. Au redémarrage, tout est donc relu.
  - Cas d'usage touchés : `SearchPages`, `FindPages`, `GetBacklinks`, `GetPageTree` sans `open`, et `move_page` (`_rebase_links_to`, qui parcourt tout le workspace **sous le verrou d'écriture**).
- Impact :
  - Recherche, choix de page et rétroliens prennent environ 30 s par appel à la taille cible (mesuré sur Mac).
  - Pendant un déplacement, toutes les écritures sont bloquées.
  - La mémoire du processus monte à 432 Mo, et elle croît avec le nombre de pages.
- Piste :
  1. Index persistant et incrémental, derrière un nouveau port `PageIndex`. SQLite FTS5 est dans la bibliothèque standard. L'index serait mis à jour par les écritures du wiki et par le surveillant de fichiers. Il servirait : titres, liens, rétroliens, texte, parent.
  2. `outline()` ne serait plus appelé sur un chemin de requête.
  3. Le recalcul des liens au déplacement interrogerait l'index des rétroliens au lieu de tout parcourir, et se ferait hors du verrou global : verrou par fichier ou relecture avec vérification de version.
  4. Ajouter un test de charge (marqueur `charge`) avec seuils, lancé avant chaque livraison.
- Effort : **L**. À court terme, porter le plafond au-delà de la taille cible demande **S**, au prix d'une mémoire qui croît avec le nombre de pages.

### S2. La migration au démarrage cache tout le contenu d'un workspace dès qu'un fichier `.md` apparaît à sa racine
- Constat : `move_old_workspaces_into_wiki` (`infrastructure/markdown_fs/layout.py:20`) considère comme « ancien rangement » tout workspace qui a un `.md` à sa racine. Il range alors **tout** dans `wiki/`, y compris le dossier `wiki/` existant.
  - Reproduction (scratchpad) :
    - avant : `ws/wiki/accueil.md` et `ws/notes.md` ;
    - après le démarrage : `ws/wiki/notes.md` et `ws/wiki/wiki/accueil.md`.
  - Le wiki affiche alors `notes.md` comme page principale, et les vraies pages ne sont plus accessibles.
  - La migration se relance à chaque démarrage, sans marqueur de version.
- Impact : il suffit qu'une personne, Obsidian ou un futur « outil du workspace » (c'est l'objectif de l'étape 43) dépose un `.md` à la racine. Les données ne sont pas effacées, mais elles disparaissent du wiki et la réparation se fait à la main.
- Piste :
  1. Ne migrer que si `wiki/` n'existe pas.
  2. Écrire un marqueur de version du format par workspace, par exemple `.format`.
  3. Faire des migrations numérotées et idempotentes, chacune avec son test.
  4. Ajouter le test de la reproduction ci-dessus.
- Effort : **S**.

### S4. Carte mentale et Kanban : après une erreur réseau, plus rien n'est enregistré, sans aucun message
- Constat : les enregistrements passent par une file de promesses (`saving = saving.then(…)`, `web/mindmap.js:113-128`, `web/kanban.js:39-46`).
  - Dans le `catch`, la relecture `await api(url)` n'est pas protégée. Si elle échoue (coupure, session expirée, erreur 5xx), la file reste rejetée.
  - Tous les enregistrements suivants sont alors ignorés, et l'interface continue d'afficher les changements.
  - Le Kanban affiche le message de la première erreur, puis plus rien. La carte mentale n'affiche aucun message, car il est placé après la relecture.
  - `refresh()` de la carte mentale peut casser la file de la même façon.
- Impact : tout ce qui est fait jusqu'au rechargement de la page est perdu, sans avertissement.
- Vérifié par lecture du code, pas par un test exécuté.
- Piste : `saving = saving.then(task).catch(report)`, puis une file d'enregistrement commune aux deux modules, avec un test unitaire.
- Effort : **S**.

### S5. Commentaires Kanban : n'importe quel compte peut signer au nom d'un autre
- Constat :
  - l'auteur et la date d'un commentaire sont fixés par le navigateur (`web/kanban.js:459`) ;
  - « modifier ou supprimer les siens » n'est contrôlé que dans l'interface (`web/kanban.js:422`) ;
  - le `PUT` du tableau accepte l'auteur tel quel (`api/kanbans.py:24-28`, `106-108`) ;
  - les IA sont invitées à « signer de leur nom de clé » (`api/mcp.py:93`), ce qui revient à une déclaration ;
  - le login est lu dans le DOM, rempli en parallèle du premier affichage (`web/app.js:440`, `910-912`) : à l'ouverture directe d'un tableau, l'auteur peut être vide.
- Impact : la signature des commentaires n'a aucune valeur.
- Piste :
  1. Le serveur fixe l'auteur (session ou nom de clé) et la date des nouveaux commentaires.
  2. Il refuse de modifier les commentaires d'autrui, en comparant avec la version enregistrée.
  3. Ou bien une route dédiée aux commentaires.
- Effort : **M**.

### S6. Conflit d'édition sur un bloc : le texte en cours de saisie est perdu
- Constat : en cas de conflit (409), la page est relue et tout est redessiné (`web/block-editor.js:85-99`). La zone de saisie disparaît, avec seulement un message. Le Kanban remplace le changement local par la version du serveur (`web/kanban.js:43-45`), et le titre revient à l'ancien texte (`web/app.js:714`).
- Impact : c'est un cas courant, puisqu'une IA (MCP) ou Obsidian écrivent sur les mêmes pages que les personnes.
- Piste : conserver le brouillon, relire la page, puis rouvrir le bloc avec le texte saisi, ou rejouer l'opération comme le fait déjà la carte mentale. Voir M8.
- Effort : **M**.

---

## Majeur

### M1. Le port `WorkspaceRepository` est obèse : 36 méthodes, plusieurs responsabilités
- Constat : un seul port mélange :
  - le stockage des pages ;
  - la corbeille ;
  - les pièces jointes ;
  - l'historique de rangement (`move_page`) ;
  - le **format** des liens (`link_markdown`, `attachment_markdown`, `fix_links`, `blocks_of`) ;
  - les types de page (`read_board`, `write_board`, `read_mindmap`, `write_mindmap`) ;
  - l'arborescence (`outline`, `has_children`, `save_outlines`).
- Impact :
  - Chaque nouveau type de page ou outil (TODO : Kanban pour l'IA, autres outils du workspace) ajoute des méthodes au port, au dépôt fichier et au faux de test (`tests/fakes.py`, 299 lignes).
  - Un autre stockage, ou un index (S1), demanderait de tout réimplémenter.
- Piste : découper en ports ciblés (interface segregation) :
  - `PageStore` (lire, écrire avec version, créer) ;
  - `Trash` ;
  - `Attachments` ;
  - `PageIndex` (S1) ;
  - `LinkFormat` (format des liens, côté domaine ou infrastructure, sans entrée/sortie) ;
  - un `TypedPageStore[T]` générique pour les pages typées.

  Faire migrer les cas d'usage un par un.
- Effort : **L**, progressif.

### M2. Le dépôt fichier est une classe à tout faire (687 lignes, 67 fonctions)
- Constat : `FileSystemWorkspaceRepository` gère dans la même classe :
  - la lecture et l'écriture ;
  - trois caches ;
  - la persistance des résumés ;
  - la corbeille ;
  - les pièces jointes ;
  - la réécriture des liens du workspace ;
  - les formats Kanban et carte mentale ;
  - la création de workspace.

  Il partage un seul verrou global (`_write_lock`).
- Impact : les risques de régression se concentrent dans ce fichier. Le verrou global fait attendre toutes les écritures derrière la plus lente (S1, déplacement).
- Piste : un adaptateur par port (M1), avec un module partagé `layout` qui résout les chemins.
- Effort : **M**, à faire avec M1.

### M3. Les deux adaptateurs IA (GPT et MCP) sont écrits deux fois
- Constat :
  - `api/gpt.py` (653 lignes) et `api/mcp.py` (421 lignes) exposent les mêmes 22 opérations ;
  - chacun instancie ses propres cas d'usage et rédige ses propres descriptions, par exemple « Remplace le contenu d'une seule section… » écrit deux fois avec des variantes ;
  - les règles d'usage pour l'IA (`INSTRUCTIONS`) ne sont que dans MCP.
- Impact :
  - Chaque outil IA se code, se documente et se teste deux fois.
  - Les descriptions dérivent, alors qu'elles sont la documentation que l'IA lit.
  - Les GPT disparaissent le 11 décembre 2026.
- Piste :
  1. Un catalogue unique d'opérations (nom, description, schéma d'entrée, fonction), dont les deux adaptateurs sont générés.
  2. Ou, plus simple : décider de supprimer l'API GPT après le 11 décembre 2026 et ne plus la faire évoluer d'ici là.
- Effort : **M**, ou **S** pour la suppression.

### M4. Le point d'assemblage et les routes sont mêlés dans une fonction de 376 lignes
- Constat : `create_app` (`api/app.py`) fait tout à la fois :
  - l'authentification (middleware) ;
  - le cycle de vie (lecture d'avance, historique, SSE, MCP) ;
  - l'instanciation des cas d'usage ;
  - 32 routes en fermetures.

  Les cas d'usage sont aussi instanciés une deuxième et une troisième fois dans `create_gpt_app` et `create_mcp`. Certaines routes court-circuitent les cas d'usage pour appeler directement le dépôt (`download`, `open_file`).
- Impact :
  - Ajouter une route oblige à modifier ce fichier.
  - Aucune vue d'ensemble des dépendances.
  - Pour une IA, il faut lire 376 lignes pour savoir où se brancher.
- Piste :
  1. Un conteneur explicite (`Services`, dataclass des cas d'usage), construit une seule fois dans `main.py`.
  2. Un `APIRouter` par domaine (pages, corbeille, historique, pièces jointes, connexion), comme c'est déjà fait pour Kanban et cartes mentales.
- Effort : **M**.

### M5. Ajouter un type de page touche une dizaine d'endroits
- Constat : les cartes mentales et le Kanban sont câblés à la main dans :
  - le domaine (`is_mindmap`, `is_kanban`, `check_editable_property` appelé depuis les cas d'usage de pages) ;
  - le port et le dépôt (4 méthodes) ;
  - deux formats ;
  - deux couples application/API ;
  - les instructions et descriptions IA (`KANBAN_FIELD`, `MINDMAP_FIELD`) ;
  - `page_content` ;
  - le faux de test ;
  - le front.

  La logique IA des cartes (`AiMindMaps`) est rangée dans la couche `api` alors qu'elle orchestre des opérations du domaine.
- Impact : le coût d'un nouveau type ou d'un nouvel outil est élevé, et ce coût se répète à chaque fois.
- Piste :
  1. Une interface `PageType` (nom, format lire/écrire, règles : pas de sous-pages, propriétés réservées, description pour l'IA), avec un registre.
  2. Déplacer `AiMindMaps` dans `application`.
- Effort : **M**.

### M6. L'interface repose sur trois fonctions géantes, et sa logique ne se teste que dans un navigateur
- Constat :
  - `attachMindMap` (722 lignes), `attachBlockEditor` (672 lignes) et `attachKanban` (456 lignes) représentent 50,5 % du JS ;
  - dans chacune, l'état, le rendu DOM, le réseau et les gestes partagent les mêmes variables ;
  - il n'existe aucun test JS unitaire, alors que des fonctions pures sont déjà extractibles :
    - chemins et `moveNode` de la carte ;
    - `moveCard` et `moveColumn` ;
    - calcul de l'arborescence ouverte ;
    - normalisation de la recherche ;
    - `text-editing.js`, déjà pur.
- Impact : la règle TDD du projet ne s'applique côté interface qu'à travers Playwright (134 tests, lents). Chaque évolution touche un fichier de 450 à 850 lignes.
- Piste :
  1. `node --test` sans build, puisque les modules ES s'importent tels quels.
  2. Extraire un modèle pur par module, puis une file d'enregistrement, puis la vue.
- Effort : **S** pour l'outillage, **L** pour le découpage.

### M7. L'arborescence de l'interface ne tient pas la charge
- Constat : chaque page visitée ajoute ses ancêtres à l'ensemble des branches ouvertes (`web/app.js:143-144`). Cet ensemble est gardé dans le navigateur ; une branche n'en sort que si la personne la replie à la main (`web/app.js:160`). Il est renvoyé dans l'adresse (`?open=…`) à chaque navigation (`web/app.js:119-129`).
  - Le serveur utilise h11 (httptools n'est pas installé), dont la limite par défaut est de 16 Ko pour une requête incomplète. Cette limite est lue dans le code de h11 ; le refus n'a pas été provoqué en test.
  - Chaque branche ouverte renvoie tous ses enfants, sans pagination, et tout est redessiné à chaque clic.
- Impact : sur un grand workspace, l'arborescence finit par ne plus se charger, et elle devient lente bien avant.
- Piste :
  1. Une route « enfants d'une page », paginée.
  2. Ne demander que la branche dépliée.
  3. Plafonner l'ensemble gardé.
  4. Virtualiser les longues listes.
- Effort : **M**.

### M8. Les conflits d'édition sont gérés de six façons différentes
- Constat : la version circule dans le corps des requêtes, et chaque module réagit au 409 à sa façon :
  - blocs : la saisie est perdue ;
  - source : le brouillon est gardé ;
  - carte : l'opération est rejouée ;
  - Kanban : la version du serveur écrase le changement local ;
  - titre : retour à l'ancien texte ;
  - propriétés : simple message.

  La suppression et le déplacement n'envoient aucune version. Le client d'API (`web/app.js:24-44`) est incomplet :
  - les chemins sont reconstruits 20 fois ;
  - l'envoi de pièce jointe le court-circuite ;
  - `response.json()` est appelé avant de tester le statut.
- Piste :
  1. Un module `api-client.js` (chemins, fonctions par ressource, erreurs non-JSON).
  2. Une seule politique de conflit : rejouer, sinon garder le brouillon.
  3. Une version exigée aussi pour la suppression et le déplacement.
- Effort : **M**.

---

## Modéré

### Mo1. La documentation d'architecture contredit le code
- Constat : `spec/technique/architecture.md:8` affirme « Aucun cache : chaque requête relit le disque ». Le code a trois caches LRU et un fichier de résumés gardé entre deux lancements. `directive.md` n'oblige à tenir à jour que `docs/mcp.md` et `docs/migration.md`. Un dossier vide `spec/technique ` (avec une espace à la fin) traîne à côté de `spec/technique`.
- Impact : une IA qui suit la documentation raisonne sur un système qui n'existe pas, et c'est justement l'auto-documentation visée.
- Piste :
  1. Ajouter `spec/technique/architecture.md` à la directive « mise à jour dans le même commit ».
  2. Ajouter une section « limites mesurées » (charge, mémoire).
  3. Supprimer le dossier en double.
- Effort : **S**.

### Mo2. Le faux dépôt en mémoire n'est pas tenu par des tests de contrat
- Constat : `InMemoryWorkspaceRepository` (`tests/fakes.py`) réimplémente le port à la main. Il lui manque par exemple `move_page`, et aucun test n'est joué à la fois sur le faux et sur le vrai.
- Impact : les tests des cas d'usage peuvent passer sur un comportement que le vrai dépôt n'a pas.
- Piste : une suite de contrat paramétrée (`@pytest.fixture(params=[mémoire, fichiers])`), à prévoir par port avec M1.
- Effort : **M**.

### Mo3. Les opérations sur plusieurs fichiers ne sont pas atomiques
- Constat :
  - `MovePage` fait trois à quatre écritures successives : retirer le lien de l'ancien parent, déplacer, réécrire les liens, ajouter le lien au nouveau parent ;
  - `CreateBoard` en fait deux ;
  - `CreateChildPage` et `AttachFile` compensent dans un `except`.

  Un arrêt brutal du wiki entre deux étapes laisse une page sans lien ou un tableau vide. Rien n'est perdu, mais il faut réparer à la main.
- Piste : un journal d'intention (fichier « opération en cours » rejoué ou annulé au démarrage), ou au minimum une vérification de cohérence au démarrage qui signale les pages sans lien.
- Effort : **M**.

### Mo4. `use_cases.py` est un fichier fourre-tout (914 lignes, 45 classes)
- Constat : il réunit la lecture et l'écriture des pages, les opérations pour l'IA, l'import PDF et web, la transcription et le déplacement. Deux ports (`Extractor`, `Browser`) y sont déclarés au lieu de `ports.py`.
- Piste : un module par fonctionnalité (`pages.py`, `ai_writing.py`, `imports.py`, `trash.py`, `moves.py`), à l'image de `kanbans.py` et `mindmaps.py`, et tous les ports dans `ports.py`.
- Effort : **S**.

### Mo5. Les règles du Markdown et les listes de référence sont réparties en plusieurs copies
- Constat :
  - les titres sont reconnus par une expression régulière dans le domaine (`domain/editing.py:27`) et par markdown-it dans l'infrastructure ;
  - la normalisation de la recherche est recopiée dans `web/search.js` ;
  - les couleurs existent en 3 copies ;
  - les types de callout en 3 copies ;
  - le marqueur « Transcription en cours… » est recopié dans le front ;
  - les conventions de listes et de cases à cocher sont appliquées par le front sur le Markdown brut.
- Impact : ces copies dérivent sans que personne ne s'en aperçoive.
- Piste :
  1. Le serveur expose ces listes (route de configuration).
  2. Basculer une case à cocher devient une action du serveur.
  3. Les sections sont repérées à partir des blocs déjà analysés.
- Effort : **S à M**.

### Mo6. L'historique dépend d'un surveillant de fichiers et d'une attribution approximative
- Constat :
  - une version git n'est enregistrée que si le surveillant de fichiers (`watchfiles`, sur toute la racine) voit le changement. Une modification que le surveillant ne voit pas ne donne aucune version ;
  - l'auteur est « le dernier qui a écrit dans le workspace depuis 60 s » (`application/history.py:22-35`). Avec deux personnes, la version peut être signée par la mauvaise ;
  - une clé d'API qui écrit est notée comme auteur sur tous ses workspaces.
- Piste :
  1. Les écritures du wiki signalent elles-mêmes le changement, avec leur auteur, au `VersionRecorder`.
  2. Le surveillant ne sert plus qu'aux modifications faites hors du wiki.
- Effort : **M**.

### Mo7. Aucun outillage qualité automatique
- Constat : pas de linter ni de vérification de types configurés (aucune section `ruff` ou `mypy` dans `pyproject.toml`), pas d'intégration continue, pas de hook avant commit. Les tests se lancent à la main.
- Impact : la règle TDD et les directives reposent uniquement sur la discipline de chacun, IA comprise.
- Piste :
  1. `ruff` et `mypy --strict` sur `domain` et `application`.
  2. Un hook avant commit qui lance les tests hors navigateur (33 s).
  3. Une CI qui lance aussi Playwright.
- Effort : **S**.

### Mo8. Fragilités de l'interface
- Constat :
  - course à la navigation : une réponse lente d'une page A peut s'afficher sous l'adresse d'une page B (`web/app.js:855-906`) ;
  - le direct (SSE) n'a pas de gestionnaire d'erreur : après une session expirée, il s'arrête sans rien dire, et une page créée par l'IA n'apparaît dans l'arborescence qu'à la navigation suivante ;
  - les brouillons Kanban (commentaire, description) sont écrasés quand on coche une case ;
  - l'état global est dispersé, et l'état « en saisie » est déduit d'une classe CSS.
- Piste : un compteur de navigation, la reconnexion du SSE avec un événement « arborescence changée », un registre des éditeurs ouverts.
- Effort : **S** pour chacun.

### Mo9. L'application n'envoie aucune politique de sécurité de contenu
- Constat : l'index et le JS sont servis sans `Content-Security-Policy`. Aucune vérification de l'en-tête `Origin` n'est faite sur les écritures. Le risque est faible grâce au cookie `SameSite=Lax` et aux corps JSON. À croiser avec `docs/raport_secu.md`.
- Piste : `default-src 'self'` et un contrôle d'`Origin` sur les méthodes d'écriture.
- Effort : **S**.

---

## Mineur

- **Mi1.** Les écritures « atomiques » (`_write_atomically`, comptes, clés) ne font pas de `fsync` avant `os.replace`.
- **Mi2.** `pyproject.toml` a gardé `description = "Add your description here"`.
- **Mi3.** Le front mélange `confirm()` natif (5 fois) et `confirmDialog` (4 fois). Il contient du code en double : sérialiseur, file d'enregistrement, saisies en ligne. Le CSS est un seul fichier de 901 lignes.
- **Mi4.** Le contrat de l'API n'est pas décrit côté front (aucun typedef JSDoc). Pour connaître la forme d'une page, il faut lire `api/schemas.py`.
- **Mi5.** La date des commentaires Kanban vient de l'horloge du navigateur, sans fuseau.
- **Mi6.** La limitation des essais de connexion est en mémoire : elle est remise à zéro à chaque redémarrage.

---

## Points forts à préserver

- **Architecture hexagonale réelle** : le sens des dépendances est respecté partout (mesuré), le domaine est pur (dataclasses figées, aucune entrée/sortie), les ports sont des `Protocol`, les adaptateurs sont injectés depuis `main.py`.
- **TDD effectif** : 981 tests (847 + 134), 97 % de couverture du serveur, une suite rapide (33 s).
- **Concurrence optimiste** : la version est une empreinte du fichier, et elle est vérifiée sous verrou à chaque écriture.
- **Sécurité soignée** :
  - téléchargements protégés contre l'accès au réseau local (adresse vérifiée puis épinglée, redirections revérifiées) ;
  - pièces jointes servies en `sandbox` ;
  - scrypt et comparaisons à temps constant ;
  - sessions révocables ;
  - aucun `innerHTML` alimenté par du contenu.
- **Lisible par une IA** : chaque module et chaque classe commence par une docstring en français qui explique l'intention. Le Markdown reste le seul format de vérité, compatible Obsidian.

---

## Ordre de traitement proposé

| # | Problème | Effort |
|---|---|---|
| 1 | S2 : corriger la migration au démarrage | S |
| 2 | S4 : rendre la file d'enregistrement carte et Kanban robuste | S |
| 4 | Mo1 et Mo7 : documentation d'architecture tenue à jour, outillage qualité | S |
| 5 | S5 : auteur des commentaires fixé par le serveur | M |
| 6 | S1 : index persistant (`PageIndex`), test de charge à 100 000 pages | L |
| 7 | S6 et M8 : client d'API et politique de conflit unique | M |
| 8 | M7 : arborescence par branche, paginée | M |
| 9 | M3 : catalogue unique des outils IA, ou abandon du GPT après le 11/12/2026 | M |
| 10 | M1, M2, M4, M5 : découpage des ports, du dépôt, de `create_app` ; registre des types de page | L, progressif |
| 11 | M6 : tests JS unitaires, puis découpage des trois grosses fonctions | S puis L |

Les tests navigateur (134) restent à lancer une fois le test de sécurité terminé.

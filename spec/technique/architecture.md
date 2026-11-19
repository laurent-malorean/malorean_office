# Architecture technique

Référence fonctionnelle : `spec/spec-fonctionnelles.md`. Périmètre et décisions de chaque étape : `spec/etapes.md`.

## Principes

- Headless : l'API est le seul point d'entrée ; le front web est un client de l'API comme un autre (IA, futur MCP).
- Les fichiers Markdown sont la seule source de vérité. Ce qui en est gardé en mémoire est vérifié à chaque requête d'après la date, la taille et l'inode du fichier : un fichier modifié à la main est visible au rechargement.
- Mémoire **propre à chaque workspace** (`files.py` `WorkspaceMemory`) : pages ouvertes (100 au plus), titres des sous-pages, index des liens, index du texte. Un workspace n'en partage rien avec un autre (ni mémoire, ni limite, ni fichier).
- **Découpage par intention** (`indexes.py`) : choisir une page par son titre et l'arborescence lisent les **titres** (index des titres : chaque titre relu dans l'en-tête de son fichier seulement quand il a changé) ; les pages qui pointent ici, le déplacement et l'ordre des sous-pages lisent l'**index des liens** (liens de chaque page, et à l'envers) ; la recherche lit l'**index du texte** (titre et texte sans mise en forme, et les mêmes déjà en minuscules sans accents : une recherche ne replie que ses mots). Chaque index ne relit que les pages modifiées depuis ; il est gardé d'un lancement à l'autre dans `<workspace>/.index/` (`titres.json`, `liens.json`, `textes.json`), hors du wiki et de son historique. Au lancement, `prepare` met les index de chaque workspace à jour d'un seul parcours.
- TDD, couche par couche (domaine → persistance → cas d'usage → API) ; le front est testé dans un vrai navigateur (Playwright pour Python, `tests/navigateur/`).
- Les couches au-dessus du stockage sont testées avec un faux stockage en mémoire (`tests/fakes.py`) ; `tests/contract/` joue les mêmes tests sur ce faux et sur le vrai (fichiers Markdown), par le seul port `WorkspaceRepository` : un comportement du faux qui s'écarte du vrai fait échouer ces tests.
- Les tests utilisent un jeu de données figé (`tests/donnees/`, copie des exemples) : ils ne dépendent pas des pages en cours d'écriture et ne les touchent jamais.
- Markdown non reconnu : bloc rendu en texte brut (source d'origine) ; élément en ligne non reconnu rendu par son texte.
- Toute l'API est réservée aux comptes connectés (voir « Connexion » ; mode d'emploi : `docs/connexion.md`).

## Environnement

- Python 3.13, environnement géré par **uv** (venv + lockfile). Pas de Docker.
- Lancement : `uv run wiki` → serveur uvicorn sur le port **8090**.
- Cible de production : Raspberry Pi OS (Linux), service systemd `uv run --no-dev wiki`, publié par Tailscale Funnel (voir `docs/installation.md`).
- Développement : `uv run uvicorn wiki.main:build_app --factory --reload --reload-dir src --port 8090`.
- Variables d'environnement, ou fichier `.env` à la racine (exclu de git) : `WIKI_WORKSPACES` (racine des workspaces, défaut `workspaces/`), `WIKI_ACCOUNTS` (comptes, défaut `_SECRET/comptes.txt`), `WIKI_SECRET_KEY` (signature des sessions, créée dans `.env` au premier lancement), `WIKI_SECURE_COOKIES=1` (en HTTPS), `WIKI_API_KEYS` (clés d'API, défaut `_SECRET/cles-api.txt`), `WIKI_WEB` (front), `WIKI_HOST` (défaut 127.0.0.1).
- Comptes : `uv run wiki-compte ajouter <login>` (voir `docs/connexion.md`). Clés d'API : `uv run wiki-cle creer <nom> --workspace <ws> [--workspace <ws2>…]`, `wiki-cle workspaces <nom> <ws>…` (voir `docs/chatgpt.md`).
- Tests : `uv run pytest` (tout) ; `uv run pytest -m "not navigateur"` (rapides, sans navigateur) ; `uv run pytest -m charge` (tests de charge, seulement sur demande : un workspace de 10 000 pages généré, `WIKI_CHARGE_PAGES` pour en changer ; durée maximale par opération, résumé des durées et de la mémoire à la fin ; une opération encore trop lente est marquée échec attendu, `xfail` strict, à retirer quand elle passe).
- Tests de l'interface sans navigateur : `tests/interface/*.test.mjs`, lancés par `node --test` (sans outil de construction : les modules de `web/` s'importent tels quels) et joués par pytest (`tests/interface/test_interface.py`, ignoré si Node manque). Logique sans écran à tester ainsi : `rebase-edit.js`, `pending-saves.js`, `save-queue.js`, `text-editing.js`, `mindmap-tree.js` (arbre de la carte), `kanban-board.js` (déplacements du tableau), `crm-model.js` (règles de l'écran du CRM).
- Contrôles avant chaque commit : `.githooks/pre-commit` (activé par `git config core.hooksPath .githooks`) : analyse du code (`ruff check --select F`), puis tests rapides (`-m 'not navigateur'`), et, sur demande, les tests dans le navigateur (`WIKI_NAVIGATEUR=1`, ou `git config wiki.navigateur true`) ; un échec refuse le commit.
- Première installation du navigateur de test : `uv run playwright install chromium` (téléchargé dans le cache de la machine, hors du projet).

## Couches

```
src/wiki/
  domain/
    model.py       Workspace, Page, blocs, liens, titres et noms, corbeille — aucune I/O
    editing.py     opérations d'édition par blocs (insérer, remplacer, supprimer, déplacer)
    search.py      règles de recherche (normalisation, correspondance, score, extrait)
  application/
    ports.py       interfaces (erreurs métier ; stockage par rôles : Workspaces, PageStore, Attachments,
                   Links, Moves, Trash, TypedPages, PageTitles, PageLinks, PageTexts, Indexes, réunis dans WorkspaceRepository)
    reading.py     cas d'usage pour lire et trouver (OpenPage, GetBranch, SearchPages, FindPages, GetBacklinks…)
    writing.py     modifier une page (EditBlocks, SavePageSource, CreateChildPage, AttachFile, SetProperty, MovePage…)
    trash.py       la corbeille (DeletePage, RestorePage, PurgeTrash)
    ai_writing.py  pour une IA, sur la version du moment (AppendToPage, ReplaceSection, ReadPage, CreatePageAtEnd…)
    imports.py     importer depuis une adresse (ImportPdf, ImportPage, SetTranscript)
    card_comments.py, card_pages.py, kanbans.py, mindmaps.py, crm.py, intent_log.py, intents.py, history.py
                   commentaires signés par le wiki (cartes, actions), pages de cartes, gestes sur plusieurs fichiers, historique
  infrastructure/markdown_fs/
    markdown_parser.py  Markdown → blocs (+ Markdown de chaque bloc)
    markdown_writer.py  Markdown de chaque bloc → corps de page
    page_links.py       chemins Markdown relatifs ↔ identifiants de page
    files.py            base : emplacements, mémoire des fichiers lus, un verrou d'écriture par workspace, écriture vérifiée
    page_files.py, indexes.py, attachments.py, links.py, trash.py, moves.py, typed_pages.py
                        un rôle du stockage chacun (pages, titres et index, pièces jointes, liens, corbeille, déplacement,
                        pages typées)
    repository.py       FileSystemWorkspaceRepository : les rôles réunis (port WorkspaceRepository)
  api/
    schemas.py     contrats JSON (pydantic) et conversion depuis le domaine
    app.py         assemblage : connexion (sessions, clés d'API), limites, cycle de vie, serveur MCP
    pages.py, trash.py, history.py, attachments.py, mindmaps.py, kanbans.py, crm.py
                   routes par sujet (APIRouter), qui n'appellent que des cas d'usage
    errors.py      erreurs métier → codes HTTP
    mcp.py         serveur MCP (outils pour les IA) ; ai_models.py, ai_mindmaps.py : ses réponses
  main.py          point d'assemblage (API + stockage), lancement du serveur
web/               front statique, modules ES sans build
  app.js           l'assemblage : connexion, affichage d'une page, navigation ; les parties de l'écran sont à part :
                   shell.js (contenu, fil d'Ariane, boutons d'une page), sidebar.js (sélecteur de workspace, ouverture et
                   repli), sidebar-tree.js (arborescence), outline.js (table des matières), page-tools.js (déplacer,
                   versions), trash-view.js (corbeille), offline-ui.js (pages gardées hors connexion)
  render.js        rendu des blocs (un type = une fonction) et du texte (une marque = une balise)
  block-editor.js  édition bloc par bloc : la saisie d'un bloc (menu « / », lien « [[ », raccourcis) ; s'appuie sur
                   block-model.js (règles de la saisie, sans écran, testées par node --test), block-edits.js (envoi des
                   opérations, refaites si la page a changé ailleurs), block-handle.js (poignée : menu du bloc,
                   glisser-déposer), block-create.js (page, carte, tableau, pièce jointe, PDF créés à l'endroit d'un bloc)
  source-editor.js édition de tout le Markdown
  dictation-model.js, dictation-engines.js, dictation-button.js
                   dictée vocale : où et comment le texte dicté s'insère (sans écran, testé par node --test) ; le moteur
                   (reconnaissance du navigateur, relance si le navigateur coupe, messages de refus ; interchangeable) ; le
                   bouton micro (`dictatable(textarea)` rend le champ avec son bouton, qui ne prend pas le focus, et son
                   texte provisoire et une ligne d'état sous le champ, qui reste visible quand un clavier cache les messages du bas de l'écran ; le moteur peut donner `onState("audio" | "speech")`, et une erreur inconnue est écrite avec le texte du navigateur). Accroché à la description d'une action CRM, aux notes, à la description et aux
                   commentaires d'une carte Kanban, au Markdown d'une page, au bloc de page en saisie (`block-editor.js` : un bloc qui perd le focus s'enregistre et se ferme, sauf quand le focus est parti parce que le bouton micro est pressé, `micPressed` ; le focus revient au champ au relâchement). Tests navigateur : fausse reconnaissance vocale.
  api-client.js    le client du serveur, pour toute l'interface : adresses (workspaceUrl, pageUrl), envoi (JSON ou
                   fichier), erreurs lues même sans JSON, session expirée → écran de connexion
  config.js        les listes du serveur (/api/config)
  search.js, notify.js, dom.js, save-queue.js, synced-document.js, rebase-edit.js, pending-saves.js
                   barre latérale (sidebar-tree.js) : seulement les pages qui ont des sous-pages ; déplier une page demande sa
                   branche ; aller sur une page relit les branches de son chemin, affichées tout de suite avec celles
                   déjà reçues ; rien n'est gardé d'une visite à l'autre
workspaces/        données d'exemple
```

Règle de dépendance : `api → application → domain` ; `infrastructure` implémente les ports d'`application`. Le domaine ne connaît ni fichiers, ni HTTP, ni pydantic (dataclasses uniquement).

Extension : un nouveau **type de page** = son `PageType` (nom, libellé, propriétés qu'il gère) dans son module du domaine, inscrit dans `domain/page_types.py` (règles communes : pas de sous-pages, propriétés réservées), et son format (lire, écrire) inscrit dans `infrastructure/markdown_fs/page_formats.py` ; le stockage le lit et l'écrit sans rien d'autre (`read_typed`, `write_typed`). Restent à écrire ses cas d'usage, ses routes, ses outils MCP et son écran.

Un nouveau type de bloc = un type dans `domain/model.py`, une règle dans `markdown_parser.py`, un schéma dans `api/schemas.py`, un renderer dans `web/render.js`. Une nouvelle mise en forme en ligne = une nouvelle marque.

## Stockage sur disque

```
workspaces/
  exemple1/                   ← un workspace = un sous-dossier de la racine ; un dossier par outil
    wiki/                     ← le wiki du workspace
      .git/                   ← historique du wiki (chaque outil a le sien)
      accueil.md              ← page principale = seul .md à la racine du wiki
      accueil/                ← enfants de accueil.md
        architecture.md
        architecture/
          api.md
      .corbeille/             ← corbeille du wiki
        20261012T170102…-api/ ← une entrée : api.md, api/, entry.json
    .operation-en-cours.json  ← déplacement en cours (journal), effacé une fois fini
```

- Au démarrage, un workspace à l'ancien rangement (pages à sa racine) est rangé dans `wiki/` avec tout son contenu, `.git` compris (`markdown_fs/layout.py`) : les chemins des pages ne changent pas pour git, l'historique est intact.

- Règle unique : les enfants de `x.md` sont dans le dossier `x/` à côté.
- Nom de fichier tiré du titre (minuscules, sans accents, tirets), figé à la création ; unique parmi les voisines, sans distinction de casse.
- Titre dans l'en-tête YAML (`title:`), seule ligne réécrite au renommage. Absent → nom du fichier.
- Identifiant d'une page : chemin relatif au workspace, sans `.md` (ex. `accueil/architecture`).
- Liens entre pages : liens Markdown relatifs ordinaires (`[API](architecture/api.md)`), résolus depuis le dossier du fichier courant.
- Ignorés : fichiers non `.md`, fichiers et dossiers cachés, dossier `x/` sans `x.md`, liens sortant du workspace.
- Workspace invalide (zéro ou plusieurs `.md` à sa racine) : non listé, erreur 422 si demandé.

## Écriture

- **Version** : empreinte (SHA-256 tronquée) du fichier. Toute écriture porte la version lue ; si le fichier a changé (wiki ou éditeur extérieur), refus 409. Vérification et écriture sous le verrou d'écriture du workspace (`WorkspaceMemory.write_lock` : un par workspace, donc une écriture longue, comme un déplacement, n'attend que celles de son workspace ; la création d'un workspace a son propre verrou) ; écriture atomique (fichier temporaire puis remplacement).
- **Refus 409 dans l'interface** : rien de ce qui a été saisi n'est perdu. Blocs : l'opération est refaite sur la nouvelle version (`web/rebase-edit.js` : blocs retrouvés par leur Markdown, au plus près de leur place ; un bloc remplacé qui a changé ailleurs n'est pas écrasé, le texte saisi est inséré juste avant lui ; un bloc à supprimer ou déplacer qui a changé ailleurs est retrouvé entre ses voisins inchangés : déplacé avec ses changements, ou supprimé après confirmation ; introuvable (voisins changés aussi) : rien n'est fait). Titre : enregistré sur la nouvelle version. Kanban : chaque carte est une page, un geste n'envoie que la carte touchée (avec sa version) ; deux changements sur deux cartes différentes ne se gênent pas ; une carte changée des deux côtés : le tableau est relu (`web/pending-saves.js`). Carte mentale : l'opération est rejouée (`replay`). Une relecture (titres mis en forme, commentaire signé, changement ailleurs) n'est prise que si rien n'a changé à l'écran depuis qu'elle a été demandée ; sans réponse du serveur (coupure), la carte ou le tableau restent tels quels à l'écran et partent avec l'enregistrement suivant (seul un refus du serveur les recharge).
- **Blocs** : à la lecture, chaque bloc de premier niveau garde son Markdown d'origine (un élément de liste avec ses sous-éléments). Les opérations du domaine travaillent sur cette suite ; `markdown_writer.assemble` recompose le corps (éléments d'une même liste collés, listes numérotées renumérotées). Recomposer une page relue redonne les mêmes blocs (testé sur tous les exemples).
- **Page enfant** : création du fichier, puis insertion du lien dans la page d'origine ; si celle-ci a changé entre-temps, la création est défaite.
- **Corbeille** : la page et son dossier d'enfants sont déplacés dans une entrée de `.corbeille/`, avec l'emplacement d'origine. Restauration vers la page parente d'origine si elle existe, sinon sous la page principale ; refus si le nom y est pris.

## Connexion

`api/app.py` n'assemble que : la connexion est dans `api/login.py` (qui fait la requête, routes, contrôle de chaque requête), les en-têtes de sécurité dans `api/security_headers.py`, la vie de l'application (lecture d'avance, versions, mise à jour en direct) dans `api/lifecycle.py`, les routes par sujet dans `api/pages.py` (navigation, lecture, rangement, imports, direct), `api/crm.py` (fiches, actions) et les autres modules `api/*.py`.

- Comptes : `_SECRET/comptes.txt` (exclu de git), une ligne `login:empreinte` ; empreinte scrypt salée (bibliothèque standard), vérification en temps constant, y compris pour un login inconnu. Géré par la commande `wiki-compte` (`src/wiki/accounts_cli.py`).
- Session : cookie `wiki_session` signé HMAC-SHA256 (`login|expiration|identifiant|marque`), HttpOnly, SameSite=Lax, Secure dès que la requête est reçue en HTTPS (directement, ou par le relais local qui l'indique dans `X-Forwarded-Proto`), ou toujours avec `WIKI_SECURE_COOKIES=1`, valable 12 h. Changer la clé secrète déconnecte tout le monde. **Révocable** : la marque est dérivée de l'empreinte du mot de passe (`Accounts.session_stamp`) et vérifiée à chaque requête, donc supprimer le compte ou changer son mot de passe ferme ses sessions aussitôt ; la déconnexion inscrit l'identifiant dans `_SECRET/sessions-revoquees.txt` (`identifiant:expiration`, oublié à l'expiration, survit aux redémarrages).
- Un intergiciel refuse (401) toute route `/api/` sans session valide, sauf connexion et déconnexion. Le front statique est public : il ne contient aucune donnée.
- Après 5 échecs en 5 minutes depuis une même adresse : refus (429) jusqu'à la fin de la fenêtre.
- En-têtes de sécurité sur toutes les réponses (`api/security_headers.py`) : `Content-Security-Policy` (`default-src 'self'`, images `data:` et `blob:` pour l'export PNG, styles posés sur les éléments permis, `frame-ancestors 'none'`, `object-src 'none'`, `base-uri 'none'`, `form-action 'self'`), `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `nosniff`, et HSTS en HTTPS ; une pièce jointe garde sa politique `sandbox`.
- Écriture venue d'un autre site refusée (403) : d'après `Sec-Fetch-Site` (autre que `same-origin` ou `none`), sinon `Origin` différent de l'hôte ; une requête avec une clé d'API et sans cookie de session n'est pas concernée (une page d'un autre site ne peut pas y joindre la clé).
- Un compte voit tous les workspaces.
- Clés d'API (accès des IA) : `_SECRET/cles-api.txt`, une ligne `nom:ws1,ws2…:empreinte SHA-256` (le premier workspace par défaut ; `set_workspaces` les change sans changer la clé) (la clé, longue et aléatoire, n'est montrée qu'à sa création ; une ligne de l'ancien format sans workspace est ignorée). Envoyée en `Authorization: Bearer <clé>`, elle ouvre l'API **pour ses seuls workspaces** (`api/scope.py`) : le middleware range les workspaces de la clé dans `request.state.workspaces` (None pour une session) et l'auteur de la requête (« clé <nom> ») signe ses écritures dans l'historique ; une dépendance commune à toutes les routes refuse un autre workspace dans l'adresse par un 404 « introuvable » (on ne révèle pas qu'il existe) ; la liste des workspaces est filtrée ; créer un workspace est refusé (403). Côté MCP, le workspace est facultatif et vaut par défaut le premier de la clé ; la recherche sans workspace couvre tous ceux de la clé (`SearchEverywhere(among=…)`) ; MCP `list_workspaces`. Commande `wiki-cle` (voir `docs/chatgpt.md`).

## Serveur MCP (plugin ChatGPT, Claude…)

- `src/wiki/api/mcp.py` (assemblage ; les outils sont rangés par sujet : `mcp_pages.py`, `mcp_mindmaps.py`, `mcp_crm.py`, et leurs parties communes dans `mcp_common.py`) : SDK officiel `mcp` (2.x, `MCPServer`), transport *Streamable HTTP* sans état et en JSON (`stateless_http`, `json_response`), routes ajoutées à l'application principale à `/api/mcp` et `/api/mcp/{clé}`. Le gestionnaire de sessions du SDK tourne dans le `lifespan` de FastAPI.
- Six outils : `search_pages`, `get_page_tree`, `read_page`, `create_page`, `append_to_page`, `replace_page`, mêmes cas d'usage que l'API principale, modèles de réponse dans `api/ai_models.py` ; annotations lecture / écriture / écrasement. Les consignes d'utilisation sont dans les `instructions` du serveur.
- Protection : le middleware de l'API (`/api/…`). La clé vient de `Authorization: Bearer`, sinon de l'adresse `/api/mcp/<clé>` : ChatGPT n'accepte, pour un serveur MCP, que l'absence d'authentification ou OAuth 2.1. La clé apparaît donc dans les journaux d'accès.
- Workspace : celui de la clé ; une personne connectée doit le préciser. Erreurs métier → `ToolError` avec le même message que l'API HTTP (`errors.error_message`).
- La protection contre le *DNS rebinding* du SDK est désactivée : le Host vaut l'adresse publique du tunnel, et l'accès dépend de la clé.

## ChatGPT

- Par le serveur MCP seulement (plugin ChatGPT). L'ancienne API pour un GPT personnalisé avec Actions (`/api/gpt`) a été retirée.
- Exposition : Tailscale Funnel (HTTPS public vers `127.0.0.1:8090`), `WIKI_SECURE_COOKIES=1`.

## Déplacer une page

- `check_move` (domaine) : ni la page principale, ni sous elle-même ou une de ses sous-pages.
- `MovePage` (cas d'usage) : déplace, ajoute le lien de la page à la fin de la nouvelle page parente, puis retire son bloc (`is_page_block` : paragraphe fait du seul lien vers elle) de l'ancienne. Dans cet ordre, un arrêt du wiki entre deux écritures laisse toujours un lien qui mène à la page (celui de l'ancienne page parente suit le déplacement) ; un déplacement refusé (nom pris) n'a rien écrit.
- `move_page` (dépôt) : note d'abord le déplacement et les nouveaux textes de la page et de ses sous-pages (`_rebased`) dans le journal du workspace (`<workspace>/.operation-en-cours.json`, hors du wiki et de son historique) ; puis déplace le fichier et le dossier (sous-pages, pièces jointes), écrit ces textes, récrit les liens de toutes les autres pages du workspace vers elle (`_rebase_links_to`, via `rebase_links` qui suit aussi les pièces jointes) et efface le journal. Un déplacement interrompu est terminé au lancement suivant (`prepare`) : chaque étape peut être refaite sans dommage.
- Routes : `POST /api/workspaces/{ws}/move/{page}` `{parent}` ; MCP `move_page`. Front : bouton « Déplacer… », choix de la page de destination avec recherche (sans la page, ses sous-pages ni sa page parente actuelle).

## Historique (git)

- Un dépôt git par workspace, dans son dossier (`.git`, caché : ignoré par le wiki et par Obsidian) ; créé au premier enregistrement, ou repris s'il existe (sauvegarde par cron). Rien d'historisé pour un workspace déjà dans un autre dépôt git (dépôt du code). Fichiers temporaires et `.obsidian/` exclus (`.git/info/exclude`).
- `GitHistory` (`infrastructure/git_history.py`, commande `git`) : `record` (un commit de tout le workspace, auteur donné, rien si inchangé), `versions` (`git log --follow` : suit la corbeille), `page_at` (fichier tel qu'il était, à son chemin d'alors ; identifiant de version vérifié : 40 caractères hexadécimaux, jamais une option de git).
- Quand et qui (`application/history.py`) : chaque écriture faite par le wiki se signale elle-même : le dépôt est enveloppé par `RecordedWrites`, qui signale après chaque écriture réussie le workspace, la page (None quand elle en touche plusieurs : déplacement, corbeille) et l'auteur, pris dans `current_author` (posé par le middleware de connexion : la personne ou « clé <nom> » ; copié dans les tâches en arrière-plan). `VersionRecorder` reçoit ces signaux et ceux du surveillant de fichiers (le même `ChangeHub` que la mise à jour en direct) et enregistre une version par workspace **et par auteur** après `history_calm` secondes de calme (3 s) : deux personnes ont chacune la leur. Un changement vu sur le disque déjà signalé par le wiki est ignoré ; sinon il est signé « hors du wiki ».
- Consulter : `PageHistory`, `OpenVersion` (page reconstruite depuis le texte d'alors : `page_from_text`), `RestoreVersion` (`write_file` : tout le fichier, avec contrôle de version).
- Routes : `GET /api/workspaces/{ws}/history/{page}`, `GET /api/workspaces/{ws}/versions/{id}/{page}`, `POST /api/workspaces/{ws}/versions/{id}/restore/{page}` `{version}`.
- Front : bouton « Historique » (liste), ancienne version affichée en lecture seule avec un bandeau « Restaurer cette version » / « Revenir à la page actuelle ».

## Mise à jour en direct (server-sent events)

- `FilePageChanges` (`infrastructure/page_changes.py`, watchfiles : inotify sous Linux, pas de relecture en boucle) signale chaque fichier de page (.md visible) créé, modifié ou supprimé, quelle qu'en soit l'origine.
- `ChangeHub` (`api/events.py`) : une tâche lit ces changements (lancée avec l'application) et les distribue aux navigateurs connectés à `GET /api/workspaces/{ws}/events` (`text/event-stream`, un message par page changée de ce workspace, commentaire toutes les 25 s pour garder la connexion à travers le tunnel).
- Front (`web/live.js`) : connexion refusée par le serveur (le navigateur ne réessaie plus) : la session est vérifiée — expirée, écran de connexion ; sinon reconnexion 3 s plus tard, puis relecture de ce qui a changé entre-temps. Connexion ouverte seulement quand l'onglet est visible (un navigateur limite à 6 les connexions simultanées vers un même site en http). À un message pour la page affichée, ou au retour sur l'onglet : la page est relue ; même version que celle affichée (nos propres enregistrements) → rien ; sinon rechargement, ou bandeau pendant une saisie.

## Import de page web depuis une adresse

- `ImportPage` (interface : position, version) et `ImportPageAtEnd` (IA). Titre et version vérifiés avant le téléchargement. Adresse invalide (`InvalidAddress`) ou locale (`ForbiddenAddress`) : erreur, rien n'est créé. Autre échec de téléchargement : page créée sans contenu, raison tirée du code de réponse (`FetchError.status`). PDF reconnu à sa signature : `ImportPdf.from_download`. `text/plain`, `text/markdown` : repris tel quel ; HTML : `WebExtractor` ; autre type : `NotAWebPage`.
- `WebExtractor` (`infrastructure/web_extract.py`, trafilatura, chargé au premier import) : contenu principal en Markdown, titres descendus de deux niveaux ; moins de 15 mots = pas de contenu (page en JavaScript dont il ne reste que l'en-tête : 6 mots mesurés ; plus courte page réelle essayée : 29).
- Navigateur (port `Browser.render(url) -> bytes`, facultatif) : si l'extraction d'une page HTML ne donne rien, la page est affichée puis extraite de nouveau ; `FetchError` du navigateur → page sans contenu, raison « le navigateur n'a pas pu l'afficher ». Pas utilisé quand le site refuse la page.
- `BrowserRenderer` (`infrastructure/web_browser.py`, Playwright Chromium sans écran, chargé au premier usage ; activé par `WIKI_IMPORT_NAVIGATEUR=1`) : un fil dédié, un affichage à la fois ; chaque requête passe par `route` : adresse vérifiée (`is_public`), requête faite sans suivre les redirections, chaque étape revérifiée (le navigateur ne voit que la réponse finale) ; WebSockets et service workers bloqués ; 30 s au plus, puis au plus 5 s d'attente du calme réseau. Mesuré (Mac) : 436 à 625 Mo au plus fort, ~1 à 3 s par page.
- Réponse : `ImportResult(page, content_imported, reason, pending)`.

## Liens écrits par une IA

- `fix_links` (`markdown_fs/page_links.py`, port `WorkspaceRepository.fix_links`) : un lien qui ne mène à aucune page depuis la page source, mais dont le chemin est celui d'une page du workspace (avec ou sans `.md`, ancre gardée), est récrit en lien relatif ; un lien `.md` vers une page absente est relevé. Liens externes, ancres seules, fichiers joints et code : inchangés. Même parcours des liens que `rebase_links` (`_map_hrefs`).
- `AppendToPage`, `ReplacePage`, `CreatePageAtEnd` (IA) : `Written(version, links)` / `Created(page, links)` ; réponses MCP : `fixed_links` [{written, fixed}], `broken_links`.
- `CreatePageAtEnd(section=…)` : `section_end` (`domain/editing.py`) : fin de la section d'un titre (avant le titre suivant de même niveau ou supérieur) ; `SectionNotFound`, `AmbiguousSection` (422).
- `ReadPage` : `PageReading.links` ; `read_page` : `links_to_fix`, `broken_links`, `unlinked_children`.
- Section : `section_range` / `replace_section` (`domain/editing.py`). `ReplaceSection` (MCP `replace_section`) : sur la version du moment ; `AppendToPage(section=…)`.
- Ce qu'une réécriture fait perdre (`ReplacePage`, `ReplaceSection`) : `Written.removed` (blocs absents après, 80 caractères, 20 au plus) et `Written.unlinked` (sous-pages liées avant, plus après) ; réponses : `removed_blocks`, `unlinked_children`.
- Suppression définitive : `purge_trash` (dépôt, supprime le dossier de l'entrée, puis retire des pages qui la citent, trouvées par l'index des liens, leurs liens vers elle et ses enfants : `page_links.unlink`, une ligne qui n'est que le lien retirée, un lien dans un texte rendu en texte ; une page de nouveau à cette place garde ses liens), `PurgeTrash` (toutes les entrées ou aucune) ; `POST /api/workspaces/{ws}/trash/purge` `{ids}` (204), 403 pour une clé d'API ; pas d'outil MCP. Front : cases à cocher, « Tout sélectionner », confirmation par `web/confirm.js` (`<dialog>`).
- `RenamePageNow` (MCP `rename_page`) ; `DeletePage` / `RestorePage` (MCP `delete_page` / `restore_page`). Propriété `transcript: wiki` (texte récupéré par le wiki, pages web et PDF) ou `ia`.
- `SetTranscript` : remplace la section `## Transcript` (jusqu'au titre de niveau 2 suivant), ou l'ajoute ; puis `transcript: ia`.
- Routes : `POST /api/workspaces/{ws}/web-imports/{page}` ; MCP `import_page`, `set_transcript`.

## Import de PDF depuis une adresse

- `ImportPdf` (position, version : interface) et `ImportPdfAtEnd` (IA : fin de la page indiquée ou de la page principale). Titre et version vérifiés **avant** le téléchargement ; un PDF se reconnaît à sa signature `%PDF-` (pas au type annoncé par le site).
- Page créée en une écriture : propriété `source`, `## Raw` (lien vers le PDF joint), `## Transcript` (`_Transcription en cours…_`). Le PDF est ensuite rangé avec la page, puis la transcription est lancée en arrière-plan (`ThreadBackground` : une tâche à la fois) ; elle remplace le message d'attente (la page a pu changer : relue et réessayée ; supprimée : abandon).
- Téléchargement (`infrastructure/web_fetch.py`) : http/https seulement ; chaque nom résolu doit donner des adresses publiques (`ipaddress.is_global` : ni la machine, ni le réseau local, ni Tailscale) ; redirections (5 au plus) revérifiées ; connexion à l'adresse vérifiée (certificat vérifié pour le nom) ; taille (`WIKI_MAX_ATTACHMENT_MB`) et durée limitées.
- Transcription (`infrastructure/pdf_transcript.py`, pymupdf4llm, licence AGPL) : mode léger par défaut (~200 Mo de mémoire au plus, mesuré sur 15 pages) ; `WIKI_PDF_LAYOUT=1` active le modèle de mise en page ONNX (meilleurs titres, ~500 Mo : risqué sur un Pi 3). Jamais d'OCR. Titres descendus de deux niveaux (sous `## Transcript`).
- Routes : `POST /api/workspaces/{ws}/imports/{page}` `{url, title, position, version}` ; MCP `import_pdf`.
- Front : « /pdf » (adresse puis titre) ; une page en attente de transcription se relit toutes les 3 s (jamais pendant une modification).

## Pièces jointes

- Rangées dans le dossier de la page (`x/`, comme ses pages enfants) : elles suivent la page dans la corbeille et à la restauration ; un lien vers un fichier rangé avec une page restaurée ailleurs est récrit (`rebase_links`).
- Le bloc est un lien Markdown ordinaire (`[rapport.pdf](x/rapport%20annuel.pdf)`) ; le lecteur en fait un `FileLink(path)` (chemin depuis la racine du workspace, tout lien relatif qui n'est pas en `.md`). Un paragraphe fait de ce seul lien s'affiche comme bloc « pièce jointe ».
- Nom : `attachment_name` (nom seul, une ligne, pas caché, pas `.md`) ; déjà pris (sans tenir compte des majuscules) → « nom 1.ext », comme Obsidian.
- Envoi : `POST /api/workspaces/{ws}/attachments/{page}?name=&position=&version=`, le fichier en corps brut ; reçu au fil de l'eau (fichier temporaire), taille maximale `WIKI_MAX_ATTACHMENT_MB` (200 par défaut, 413 au-delà). `AttachFile` range le fichier puis insère le bloc ; si la page a changé entre-temps, le fichier est retiré.
- Lecture : `GET /api/workspaces/{ws}/files/{chemin}`, réservée aux connectés ; `Content-Security-Policy: sandbox` et `X-Content-Type-Options: nosniff` : un fichier piégé (HTML, SVG) ne peut rien exécuter dans le wiki.
- Front : choix « Pièce jointe » du menu « / » et du « + » (sélecteur de fichiers).

## Propriétés (en-tête YAML, comme Obsidian)

- `Page.properties` : propriétés de l'en-tête dans leur ordre, sans `title` (`Property(name, value, editable)`). Texte ou vide : modifiable ; liste, date, nombre, booléen… : affiché (`a, b`, `2026-10-14`, `true`), non modifiable, conservé.
- `infrastructure/markdown_fs/front_matter.py` : lecture (`read_properties`) et écriture ligne à ligne (`with_title`, `with_property`, `without_property`) ; le reste de l'en-tête est conservé octet pour octet. Valeur écrite en YAML, entre guillemets seulement si nécessaire ; valeur vide écrite `nom:` comme Obsidian.
- Cas d'usage : `SetProperty`, `RemoveProperty` (avec version), `ChangePropertyNow` (IA, version du moment) ; `CreateChildPage` et `CreatePageAtEnd` acceptent des propriétés, écrites avec la page.
- Front : `web/properties.js`, bloc repliable sous le titre (état retenu dans le navigateur).

## API

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/connexion` | se connecter `{login, password}` → cookie de session |
| POST | `/api/deconnexion` | se déconnecter |
| GET | `/api/session` | compte connecté |
| GET | `/api/workspaces` | workspaces |
| POST | `/api/workspaces` | créer un workspace `{name}` |
| GET | `/api/workspaces/{ws}` | workspace et page principale |
| GET | `/api/workspaces/{ws}/tree` | arborescence des pages (`open=` : seules ces pages montrent leurs sous-pages) |
| GET | `/api/config` | les listes que l'interface lit au lieu de les recopier : `colors` (canevas Obsidian), `callout_kinds` (`web/config.js`, lu une fois) ; libellés et icônes restent à l'interface |
| GET | `/api/workspaces/{ws}/branch/{page}` | une branche de la barre latérale : les sous-pages de la page qui ont elles-mêmes des sous-pages, chacune avec `has_children` (se déplie) — `GetBranch` ; dossiers regardés, aucun fichier lu (`has_branches`) |
| GET | `/api/workspaces/{ws}/search?q=` | recherche ; `title_parts` et `snippet_parts` : le titre et l'extrait découpés, les mots cherchés marqués (`domain/search.py` `marked` : l'interface n'a pas à refaire la règle sans majuscules ni accents) |
| GET | `/api/workspaces/{ws}/pages/{page}` | page : titre, version, blocs, Markdown des blocs, fil d'Ariane, enfants, liens (existants ou non) |
| DELETE | `/api/workspaces/{ws}/pages/{page}` | envoyer dans la corbeille |
| GET / PUT | `/api/workspaces/{ws}/source/{page}` | lire / enregistrer tout le Markdown `{markdown, version}` |
| POST | `/api/workspaces/{ws}/blocks/{page}` | éditer un bloc `{action: insert/replace/delete/move, position, markdown, offset, version}` |
| PUT | `/api/workspaces/{ws}/title/{page}` | renommer `{title, version}` |
| POST | `/api/workspaces/{ws}/attachments/{page}?name=&position=&version=` | joindre un fichier (corps brut) → `{path}` |
| GET | `/api/workspaces/{ws}/files/{chemin}` | ouvrir un fichier joint |
| PUT | `/api/workspaces/{ws}/properties/{page}` | ajouter / changer une propriété texte `{name, value, version}`, `value: null` la retire → `{properties, version}` |
| POST | `/api/workspaces/{ws}/children/{page}` | créer une page enfant `{title, position, version}` |
| GET | `/api/workspaces/{ws}/trash` | corbeille |
| GET | `/api/workspaces/{ws}/backlinks/{page}` | pages qui pointent vers la page |
| GET | `/api/workspaces/{ws}/link/{page}?target=` | Markdown d'un lien de page vers target |
| — | `/api/mcp`, `/api/mcp/<clé>` | serveur MCP (voir ci-dessus) |
| POST | `/api/workspaces/{ws}/trash/{entrée}/restore` | restaurer |

Codes d'erreur : 401 connexion requise ou identifiants incorrects, 429 trop d'essais, 404 introuvable, 409 version périmée ou nom déjà pris, 422 donnée invalide (titre vide, position de bloc, page principale non supprimable, workspace invalide). Documentation interactive : `/docs` (OpenAPI).

## Librairies

| Besoin | Choix |
|---|---|
| API | FastAPI + uvicorn |
| Contrats API | pydantic (couche `api` uniquement) |
| Markdown → blocs | markdown-it-py (CommonMark + barré) ; cases à cocher et callouts reconnus sur les puces et les citations |
| En-tête | PyYAML |
| Tests | pytest, httpx2 (client de test), pytest-playwright (navigateur) — dépendances de développement uniquement |
| Front | aucune : HTML, CSS et modules JavaScript natifs |

## Cartes mentales (type de page)

- Domaine `domain/mindmap.py` : `MindMap(roots)`, `Root(node, x, y)`, `Node(text, children, note, color)` (titre sur une ligne, non vide ; couleur parmi `MINDMAP_COLORS`, écrite `<!-- couleur: … -->` au bout de la puce ; note en Markdown, écrite en citation sous la puce ; à l'ouverture, `blocks_of` la donne en blocs, `note_blocks`) ; `is_mindmap(page)` (propriété `type: mindmapping`) ; `check_can_have_sub_pages` (utilisé par `CreateChildPage` et `MovePage`).
- Format `markdown_fs/mindmap_format.py` : liste à puces ↔ arbres ; `racines: [{x: …, y: …}]` sur une ligne d'en-tête (`with_yaml_property`), le reste de l'en-tête gardé. Dépôt : `read_typed` / `write_typed` avec `MINDMAP_TYPE` (version vérifiée).
- Cas d'usage `application/mindmaps.py` : `CreateMindMap` (sous-page avec `type: mindmapping`), `OpenMindMap`, `SaveMindMap`. Routes `api/mindmaps.py` : `POST /api/workspaces/{ws}/mindmaps/{parent}`, `GET|PUT /api/workspaces/{ws}/mindmap/{page}` (carte entière en JSON). `PageOut.mindmap`, `read_page.mindmap`.
- Front carte mentale en parties : `web/mindmap-tree.js` (le modèle : l'arbre, ses opérations et leur reprise sur une autre version, branches repliées) et `web/mindmap-layout.js` (la mise en page d'après les tailles mesurées, le zoom, le cadrage), sans écran et testés par `node --test` ; `web/mindmap-view.js` (l'affichage : dessin, mesure, liens, menu, saisie) ; `web/mindmap-export.js` (l'image PNG) ; `web/mindmap.js` (l'écran : état, gestes → opérations du modèle, enregistrement) : nœuds posés puis mesurés, enfants rangés à droite (hauteur des branches), liens en courbes SVG ; carte enregistrée entière après chaque changement, par `web/synced-document.js` (version, file d'enregistrement `save-queue.js`, relectures ignorées si l'écran a changé depuis, coupure gardée à l'écran, conflit résolu en rejouant l'opération, sinon rechargé, relecture reportée pendant une saisie).
- Pour une IA : opérations nœud par nœud dans le domaine (`add_node`, `update_node`, `move_node`, `delete_node`, chemins `0.1`), `ChangeMindMap` (version du moment), `api/ai_mindmaps.py` pour MCP (`read_mindmap`, `create_mindmap`, `*_mindmap_node`). `racines` refusée par `set_page_property` sur une carte.

## Kanban (type de page)

- Domaine `domain/kanban.py` : `Card(title, description, checklists, comments, color, due, tags, column, rank)`, `Column(title, cards)`, `Board(columns)` (calculé : `board_of` range les cartes par colonne et par rang, une carte d'une colonne disparue dans la première), `check_columns`, `card_properties` / `card_from` / `card_of` (la page d'une carte), `changed_card` (sa colonne et son rang restent), `is_kanban`, `is_card`. Corps commun aux cartes et aux actions du CRM (`domain/card_body.py`) : `Checklist`, `ChecklistItem`, `Comment`, `card_body` / `split_card_body` (description, puis checklists, puis commentaires, lus dans n'importe quel ordre), `tags_value` / `tags_from`, `rank_value` / `rank_from`, `sign_page_comments`. Colonnes d'un tableau et étapes d'un CRM (`domain/board_columns.py`) : `ColumnChange(name, was)`, `column_names`, `column_plan` (renommées, supprimées ; un nom pris par une autre colonne se change en deux fois).
- Format `markdown_fs/kanban_format.py` : la page du tableau (`type: kanban`) a ses colonnes en propriété `colonnes: [À faire, En cours, Fait]` (sans elle : les trois d'un tableau neuf) ; une carte (`type: kanban-carte`), une page sous le tableau : `colonne`, `rang`, et seulement si elle les a `couleur`, `echeance`, `tags` ; son texte, le corps commun. `markdown_fs/card_page_format.py` `rewritten_page` : réécrit les propriétés d'une carte ou d'une action en place (celles ajoutées à la main restent). L'ancien format (`##` colonne, `###` carte et ses repères en commentaires) se lit encore (`legacy_board`), le temps d'être rangé.
- Commentaires signés par le wiki (`sign_page_comments`) : un commentaire déjà là reste tel quel ; un nouveau prend l'auteur connecté (session ou « clé <nom> ») et l'heure du wiki ; l'auteur modifie (date gardée) ou supprime les siens ; celui d'un autre ne change ni ne disparaît (`ForeignComment`, 422). Appliqué par `ChangeCard` (interface) et, sur la page d'une carte ou d'une action écrite en Markdown, par `SavePageSource`, `ReplacePage`, `ReplaceSection`, `AppendToPage` (`application/card_comments.py` `signed_card_page` : seul le texte change, les propriétés restent).
- Cas d'usage `application/kanbans.py` : `CreateBoard`, `OpenBoard` (colonnes, cartes en `CardEntry` avec page et version, descriptions en blocs, pages absentes), `AddCard` (à la fin de la colonne ; page nommée d'après le titre, numérotée si le nom est pris : `application/card_pages.py` `create_numbered_page`, commun avec `AddAction`), `ChangeCard` (les champs donnés ; version donnée, ou celle du moment pour une IA), `OrderCards` (la colonne et l'ordre de ses cartes ; seules les cartes dont la place change sont réécrites, `order_pages` commun avec `OrderActions` ; rend leurs nouvelles versions). Communs aux cartes et aux actions (`application/card_pages.py`) : `checked_page` (la page, si elle est du type attendu, sinon l'erreur de son type), `card_entries` (les cartes d'un tableau, les actions d'un CRM ; une page illisible ou supprimée pendant la lecture est laissée de côté), `DeleteCard` (corbeille), `ChangeColumns` (geste noté : cartes renommées, cartes des colonnes supprimées à la corbeille, puis colonnes écrites). Un ancien tableau qui a encore ses cartes dans son texte est rangé à sa première lecture (`arrange_board`, geste noté : une page par carte, noms donnés dans l'ordre du tableau, une page déjà créée n'est pas refaite, puis colonnes écrites et ancien texte retiré). Les gestes interrompus se terminent au lancement (`application/intents.py` `FinishIntents`, journal `application/intent_log.py` `run_intent`, communs au CRM et au Kanban). Routes `api/kanbans.py` : `POST …/kanbans/{parent}` (créer), `GET …/kanban/{tableau}`, `POST …/kanban-cards/{tableau}` (colonne, titre → id, version), `PUT|DELETE …/kanban-card/{carte}`, `PUT …/kanban-order/{tableau}` (colonne, cartes → versions), `PUT …/kanban-columns/{tableau}` (colonnes voulues, chacune avec le nom qu'elle portait : `ColumnChangeIn`, commun avec les étapes du CRM). `PageOut.kanban`.
- Front Kanban en trois parties : `web/kanban-board.js` (le modèle : toutes les opérations sur le tableau, sans écran, testé par `node --test`), `web/kanban-view.js` (l'affichage : tableau et carte ouverte construits d'après l'état, chaque geste appelle une action), `web/kanban.js` (l'écran : état de la saisie, gestes → opérations du modèle, puis l'enregistrement de ce qu'ils touchent) : glisser-déposer HTML (cartes, colonnes), fenêtre de la carte (`<dialog>`). Enregistrement geste par geste (`web/pending-saves.js`, testé par `node --test`) : dans l'ordre ; sans réponse, le geste repart avec le suivant ; refusé, le tableau est relu ; relu ensuite seulement quand l'affichage dépend du serveur (commentaire signé, description mise en forme, colonnes changées) ; une relecture venue d'ailleurs attend la fin d'une saisie, d'un glisser ou de la carte ouverte, et ne redessine rien si le tableau lu est celui de l'écran. La fenêtre d'une action du CRM enregistre par la même file (`web/crm-parts.js`) : un geste qui ne change rien n'envoie rien ; sans réponse, le geste repart avec le suivant ; refusé, l'écran est relu.


## CRM (types de page)

- Spécification : `spec/crm.md`. Livré : personnes et actions, Kanban des actions, entreprises, gestes sur plusieurs fichiers, outils pour les IA (livrables 46 à 50 de `TODO.md`). NODATA n'est pas une page : l'absence d'entreprise.
- Types : `crm` (le CRM, sans texte), `crm-dossier` (Personnes, Actions, bientôt Entreprises : un par sorte de fiche, créé avec sa première fiche par `_folder`), `crm-personne`, `crm-action` : une page par fiche. Le CRM, ses dossiers et ses fiches refusent toute autre sous-page (`check_can_have_sub_pages`) ; les fiches sont créées par les cas d'usage du CRM, directement avec `create_page`, sans lien dans leur dossier (les listes sont calculées). Plusieurs CRM par workspace.
- Domaine `domain/crm.py` : `Action(direction, status, date, title, channel, description, author, company, person)` (IN/OUT ; TODO, Progress, WaitingFor, Done, Cancel ; date `AAAA-MM-JJ` ; person : le nom de la page de la personne) ; `action_properties` / `action_from` / `action_of` (l'action ↔ les propriétés et le texte de sa page) ; `initial_status` (IN → TODO, OUT → choisi ou Done), `ordered` (en cours puis terminées, chacune de la plus récente à la plus ancienne), `updated` (auteur, entreprise et personne gardés) ; `company_of` (propriété `entreprise`, NODATA sans elle). Les propriétés d'une action sont réservées (`PageType.reserved`) : refusées dans le bloc « Propriétés ».
- **Checklists d'une action** : `Action.checklists` (les `Checklist` du corps commun, `domain/card_body.py`) ; le texte de la page est la description puis `#### Checklist : nom` et ses cases (`card_body` / `split_card_body`). `UpdateAction` les remplace si elles sont données, sinon les garde (`ChangeAction`, donc les IA, ne les touche pas). Côté écran, `checklistsSection` du Kanban est réutilisée dans le panneau.
- Format `markdown_fs/crm_format.py` (type `crm-action`) : `read_action`, `action_file` (titre et lignes des champs remplacés dans l'en-tête, autres propriétés gardées ; description en corps). La personne : champs (fonction, email, telephone, linkedin) en propriétés, modifiés par la route des propriétés ; notes = le texte de sa page.
- Cas d'usage `application/crm.py` : `CreateCrm`, `OpenCrm` (personnes avec entreprise, fonction et nombre d'actions en cours, total des actions en cours du CRM ; toutes les actions avec leur page, leur version et leur personne, pour le Kanban), `CreatePerson`, `OpenPerson` (ses actions : celles du dossier dont `personne` la nomme), `AddAction` (reçoit une `NewAction` ; page `date-titre`, numérotée si le nom est pris ; auteur = la personne connectée, entreprise du moment), `UpdateAction` (reçoit une `Action` ; `write_typed`, version de la page vérifiée), `Clock` (port ; `application/clock.py` : horloge de la machine, par défaut de `AddAction`, `ChangeCompany`, `CreatePerson`, `DeleteCompany`, `ChangeCard`, `SavePageSource` et des écritures IA ; seul endroit qui lit l'heure), `ChangeAction` (pour une IA : ne change que ce qui est donné, sur la version du moment ; `AddAction` et `ChangeCompany` datent d'aujourd'hui par défaut, `ChangeCompany` prend aussi la version du moment : `api/ai_crm.py` n'a plus aucune règle), `DeleteAction` (corbeille), `SaveNotes` (`write_source`). Une action illisible (modifiée à la main) est laissée de côté. Chaque geste n'écrit qu'un fichier (plus son dossier la première fois). Routes `api/crm.py` : `POST /api/workspaces/{ws}/crms/{parent}`, `GET …/crm/{crm}`, `POST …/crm-people/{crm}`, `GET …/crm-person/{personne}`, `PUT …/crm-notes/{personne}`, `POST …/crm-actions/{personne}`, `PUT|DELETE …/crm-action/{action}`. `PageOut.crm`, `crm_person`, `crm_action`.
- Entreprises : `crm-entreprise` dans le dossier `entreprises` ; `CreateCompany`, `OpenCompany` (ses personnes avec leurs 10 dernières actions, ses anciens contacts : parcours ou actions faites là), `ChangeCompany` (`Career`/`Stint`, `change_company` : le passage en cours se ferme le jour du changement). L'entreprise et le parcours d'une personne sont deux lignes de son en-tête, lues et écrites par le format du type `crm-personne` (`read_career`, `career_file`) et réservées. `CreatePerson` dans une entreprise : la page, puis son parcours. `OpenPerson` donne aussi son parcours, les entreprises du CRM et les personnes au même e-mail. Une action garde le nom de la page de l'entreprise du moment, montré par son titre. Routes : `POST …/crm-companies/{crm}`, `GET …/crm-company/{entreprise}`, `PUT …/crm-career/{personne}`.
- Gestes sur plusieurs fichiers : supprimer une entreprise (`DeleteCompany`, appelé aussi par `DeletePage` pour une page d'entreprise) passe ses personnes à NODATA (parcours fermé ce jour-là) puis l'envoie à la corbeille. Le geste est noté avant dans le journal des gestes en cours (port `Intents`, `markdown_fs/intents.py` : `<workspace>/.intentions-en-cours.json`, hors du wiki et de son historique), effacé à la fin ; chaque étape se refait sans dommage, et `FinishIntents` termine au lancement (lecture d'avance de chaque workspace) un geste interrompu. Ses écritures, faites d'affilée par le même auteur, forment une version (`VersionRecorder`). Restaurer l'entreprise ne rattache pas ses personnes.
- IA (MCP) : `api/ai_crm.py` (`AiCrmTools` : réponses des outils, gestes sur la version du moment, une modification d'action ne change que ce qui est donné) ; outils `create_crm`, `read_crm`, `read_crm_person`, `read_crm_company`, `create_crm_company`, `create_crm_person`, `change_crm_company`, `add_crm_action` (signée par la clé), `update_crm_action` ; `read_page` dit la sorte de fiche (`crm`). Documentés dans `docs/mcp.md`.
- Front : `web/crm-model.js` (sans écran, testé par `node --test` : colonnes du Kanban, Done et Cancel limités aux 10 plus récentes jours) et `web/crm.js` (page du CRM en onglets — Kanban des actions, personnes dépliables sur leurs actions, entreprises — avec le nombre d'actions en cours au bout de la ligne des onglets ; `web/crm-sheets.js` : fiches personne et entreprise ; `web/crm-parts.js` : ce qu'elles partagent avec la page du CRM — fenêtre d'une action, champs, notes, saisie d'un nom ; fenêtre d'une action commune aux deux, avec un lien vers la page de l'action) ; chaque geste est envoyé avec la version de la page touchée, puis l'écran est relu ; un 409 le relit. Une page d'action ou de dossier s'affiche comme une page ordinaire (propriétés, texte, pièces jointes).
- `web/board-view.js` : les colonnes de cartes et le glisser-déposer des cartes (carte glissée, liste où la lâcher, place où elle tombe), communs au Kanban (`kanban-view.js`) et au CRM ; ce que devient une carte lâchée reste à chaque écran.
- **Retard** (interface, `web/crm-model.js`, calculé à l'affichage, jamais écrit) : `lateDays` (jours calendaires depuis le jour qui suit la date, 0 pour une action terminée ou annulée), `isLate`, `isDueToday`, `lateLabel`, `lateCount`, `openLabel(en cours, en retard)`. `web/crm.js` : pastille rouge « En retard de N jours » ou orange « À faire aujourd'hui » à la place de la date de la carte, fond léger, chiffre rouge dans l'en-tête de la colonne, « · M en retard » dans la bannière.
- **Projets** (`domain/crm.py`, `application/crm_projects.py`) : type `crm-projet` (dossier `projets/`, une page par projet : son titre et sa propriété `couleur`), 20 couleurs (`PROJECT_COLORS`, par leur nom ; les teintes sont dans l'interface), jamais deux fois la même dans un CRM (`ColorTaken`), 20 projets au plus (`TooManyProjects`), nom unique (`AlreadyExists`, comme les entreprises). Une action a au plus un projet : propriété `projet: '[[nom-de-la-page]]'`, écrite seulement quand il y en a un (`NewAction.project`, `Action.project` ; `NotAProject` pour le projet d'un autre CRM). `CreateProject` (première couleur libre sans couleur donnée), `ChangeProject` (titre et couleur en une version : `write_typed` du format `crm-projet`), `DeleteProject` : geste sur plusieurs fichiers noté dans le journal des gestes puis terminé au lancement suivant (`FinishIntents`) — ses actions passent à « Sans projet », puis il va à la corbeille ; `DeletePage` d'un projet fait de même ; le restaurer ne lui rend pas ses actions. `OpenCrm` donne les projets (`ProjectLine`). Les aides communes aux cas d'usage du CRM sont dans `application/crm_common.py`. Routes (`api/crm.py`) : `POST …/crm-projects/{crm}` (nom, couleur facultative), `PUT …/crm-project/{projet}` (version, nom et/ou couleur ; `ColorTaken` et `TooManyProjects` → 409, `InvalidProject` et `NotAProject` → 422), `DELETE …/crm-project/{projet}` ; `GET …/crm/{crm}` donne `projects` (id, titre, couleur, version), `colors` (la palette) et, pour chaque action, `project_id`. Interface : `web/crm-colors.js` (les 20 teintes et le texte lisible dessus ; tests : 20 couleurs distinctes, écart perceptuel d'au moins 20, contraste d'au moins 4,5, mêmes noms et même ordre que le domaine) et `web/crm-projects.js` (l'onglet « Projets » : liste, nom modifiable sur place, palette où les couleurs prises sont grisées, suppression confirmée, actions en cours et en retard de chaque projet). Le projet d'une action : `project` (la page du projet, ou absent pour « Sans projet ») à l'écriture d'une action (`POST …/crm-actions`, `PUT …/crm-action`) — toujours renvoyé par l'interface, qui modifie l'action entière, y compris quand on la glisse dans une autre colonne ; `project_id` à la lecture ; la fiche d'une personne et celle d'une entreprise donnent aussi `projects`, pour la liste déroulante de la fenêtre de l'action (`web/crm-parts.js`, qui n'affiche la liste que si le CRM a des projets). Le filtre du Kanban (`web/crm.js`, règles sans écran dans `web/crm-model.js` : `visibleActions`, `toggleProject`, `keptProjects`, `projectForNewAction`) : un ensemble de projets cochés gardé pendant que la page est relue, un projet supprimé n'y est plus ; calculé à l'affichage, jamais écrit. Sur la carte du Kanban : `projectTag`, un point de la couleur du projet, son nom, un fond léger de cette couleur (plein pour le retard et « aujourd'hui », teinté pour le projet : on ne les confond pas).
- **Urgence des actions** : les règles sont dans le domaine (`late_days`, `is_due_today`, `action_changes`, sans horloge : le jour leur est donné) ; le cas d'usage `application/crm_urgency.py` (`ActionUrgency`) les applique au jour de l'horloge injectée et donne les totaux, pour « Ma journée » et le MCP (`day_clock` de `create_app`, défaut : l'horloge de la machine). L'API ne calcule rien.
- **Ma journée** : `application/crm_day.py` (`OpenDay` : les CRM du workspace sont les pages qui ont un dossier `actions` (port `PageFolders.pages_with_folder`, un parcours des dossiers sans lire de page : 0,46 s à 100 000 pages) et sont bien des CRM ; pour chacun, ses actions en retard ou du jour) ; `api/crm_day.py` (`GET /api/workspaces/{ws}/my-day`) ; `web/day-view.js` (route `#/ws/:ma-journee`, lien à côté de la corbeille ; `showWorkspaceView` de `app.js` sert aussi la corbeille).
- **Historique d'une action** : `application/crm_history.py` (`ActionHistory` : les versions de la page lues dans l'historique du wiki, un changement de statut ou de date par ligne, la création en dernier ; une version illisible comme action est ignorée) ; `api/crm_history.py` (`GET /api/workspaces/{ws}/crm-action-history/{id}`, liste vide sans historique) ; affiché sous les boutons de la fenêtre de l'action (`crm-parts.js`, `historyBlock`).
- **Ma semaine** : `web/crm-week.js` (huit colonnes : En retard, puis lundi → dimanche ; règles sans écran `weekStart`, `addDays`, `weekColumns` dans `crm-model.js`).
- **Découpage de l'écran du CRM** (`web/`, chaque fonction à 60 lignes au plus) : `crm.js` (onglets, assemblage, relecture), `crm-filters.js` (filtre par projets et recherche d'actions), `crm-board.js` (Kanban, page « Voir tout » d'un statut, lâcher une carte, ajouter une action), `crm-cards.js` (carte d'une action, pastilles d'urgence, bouton qui déplie), `crm-lists.js` (onglets Personnes et Entreprises, en arbre), `crm-projects.js` (onglet Projets), `crm-week.js`. La fenêtre d'une action est un panneau à droite (`dialog.crm-dialog`, `crm-parts.js`).

## Pages hors connexion

- Usage : sur une page de texte (ni la page principale, ni une carte, ni un tableau), « Mettre hors connexion » garde sa copie sur l'appareil ; sous l'arbre, une ligne puis la liste des pages gardées du workspace (une croix retire la copie, la page n'est pas touchée) et « Mettre à jour » (↻). Une page de la liste s'ouvre en copie, en lecture seule (`#/<ws>/:hors-connexion/<page>`, bandeau avec la date). Sans réseau, l'adresse du wiki ouvre la page principale du premier workspace ; on change de workspace et on ouvre les pages gardées ; un lien vers une page non gardée ou un fichier est grisé. La déconnexion efface tout de l'appareil.
- Seulement en HTTPS (adresse `.ts.net` de Funnel) : les navigateurs n'acceptent un service worker qu'en HTTPS (ou sur la machine elle-même). En HTTP, le wiki marche comme avant, sans hors connexion.
- `web/sw.js` (service worker) : garde les fichiers de l'interface (`SHELL`, tous ceux de `web/`, vérifié par `tests/interface/test_offline_shell.py`) ; avec réseau, chaque fichier vient du serveur et sa copie est renouvelée (une mise à jour du wiki est prise aussitôt), sans réseau la copie sert. L'API n'y passe jamais.
- `web/offline-pages.js` (sans écran, testé par `node --test`) : copies des pages choisies, page principale de chaque workspace gardée d'office (renouvelée à chaque affichage), liste des workspaces ; `update` relit tout (une page disparue garde sa copie, marquée introuvable ; sans réseau, rien ne change). Mise à jour sans bruit à chaque ouverture du wiki avec réseau, et au clic sur ↻.
- `web/offline-db.js` : le stockage, une base IndexedDB de l'origine (pas le localStorage : quelques Mo au plus, et bloquant). `web/offline-view.js` : la liste sous l'arbre et la copie (liens vers les copies gardées).
- Sans réseau (`fetch` échoue sans code HTTP), `route` passe à `routeOffline` : classe `offline` sur la page (arbre, recherche, corbeille, déconnexion et création de workspace cachés). Rien côté serveur.

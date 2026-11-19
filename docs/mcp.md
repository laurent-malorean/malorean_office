# Serveur MCP du wiki

Le wiki offre un **serveur MCP** : une IA compatible (plugin ChatGPT, Claude…) peut y chercher, lire et écrire des pages. Ce document décrit le serveur lui-même ; pour le brancher sur ChatGPT pas à pas, voir [chatgpt.md](chatgpt.md).

> Ce document est tenu à jour à **chaque évolution** du serveur MCP (outils, paramètres, règles, adresse, accès).

## Adresse et accès

| | |
|---|---|
| Adresse | `https://<machine>.<tailnet>.ts.net/api/mcp` (en local : `http://127.0.0.1:8090/api/mcp`) |
| Protocole | MCP en « Streamable HTTP », réponses JSON, sans session |
| Accès | une **clé d'API** (`uv run wiki-cle creer <nom> --workspace <ws> [--workspace <ws2>…]`) |

La clé se donne de l'une de ces deux façons :

- dans l'en-tête : `Authorization: Bearer <clé>` (à préférer) ;
- dans l'adresse, pour une IA qui ne sait pas envoyer d'en-tête : `…/api/mcp/<clé>`. Le wiki la masque dans son journal (`/api/mcp/•••`).

Sans clé valable : refus (« Connexion requise »).

## Règles

- **Les workspaces de la clé** : une clé donne accès à un ou plusieurs workspaces ; les autres sont « introuvables ». Les workspaces sont **indépendants** : chaque outil (sauf `list_workspaces`, qui les liste) exige le paramètre `workspace`, et rien ne les traverse, pas même la recherche.
- Les **consignes d'utilisation** sont envoyées par le serveur à la connexion : chercher puis lire avant de répondre, citer les pages, modifier une section plutôt que la page entière, ne remplacer une page que sur demande, ne mettre une page à la corbeille que sur demande explicite, indiquer la **source** d'un contenu venu d'internet, et pour une adresse (page web ou PDF), toujours `import_page` (jamais `create_page` avec un lien), puis `set_transcript` si le wiki n'a pas pu récupérer le contenu.
- Une requête de plus de **10 Mo** est refusée (« Requête trop volumineuse », code 413) avant d'être lue.
- Une erreur métier (page introuvable, titre déjà pris, page modifiée entre-temps…) revient à l'IA sous forme de message lisible.
- **Liens entre pages** : le chemin d'une page dans les outils (`accueil/livre/texte`) n'est pas son lien Markdown. Un lien s'écrit relativement au dossier de la page qui le contient : depuis `accueil/livre`, la sous-page `accueil/livre/texte` s'écrit `[Texte](livre/texte.md)`. `create_page`, `append_to_page` et `replace_page` corrigent un lien écrit avec le chemin complet, et signalent les liens vers des pages absentes (voir « Liens vérifiés » ci-dessous).

## Outils

| Outil | Rôle | Paramètres |
|---|---|---|
| `list_workspaces` | Les workspaces accessibles avec la clé, avec leur page principale. | — |
| `search_pages` | Cherche les pages du workspace contenant tous les mots (sans tenir compte des majuscules ni des accents) ; meilleurs résultats d'abord, avec un extrait. | `query` |
| `get_page_tree` | Une page (la page principale par défaut) puis ses sous-pages directes, dans l'ordre, avec leur profondeur ; `has_children` dit si une sous-page a elle-même des sous-pages : rappeler avec `page` pour descendre. Rien d'autre n'est lu, quelle que soit la taille du wiki. | `page` (facultatif) |
| `read_page` | Lit une page : titre, Markdown, version, chemin depuis la page principale, pages enfants, **propriétés**, `mindmap` (la page est une carte mentale), `kanban` (un tableau Kanban), `crm` (la sorte de fiche d'un CRM : `crm`, `crm-dossier`, `crm-entreprise`, `crm-personne`, `crm-action` ; absent sinon) ; et ce qui est à réparer (voir « Diagnostic de lecture » ci-dessous). | `page` |
| `create_page` | Crée une page sous une page existante ; son lien s'ajoute à la fin de la page parente, ou à la fin d'une de ses sections. Contenu et propriétés sont écrits en même temps que la page. Refusé si une page voisine porte déjà ce titre, ou si la section est absente ou en double (rien n'est créé). | `parent`, `title`, `markdown` (facultatif), `properties` (facultatif, ex. `{"source": "https://…"}`), `section` (facultatif : un titre de la page parente, ex. `FR` ; le lien va à la fin de cette section, avant le titre suivant de même niveau ou de niveau supérieur) |
| `append_to_page` | Ajoute du Markdown à la fin d'une page, ou à la fin d'une de ses sections, sans toucher au reste. Refusé si la section est absente ou en double. | `page`, `markdown`, `section` (facultatif : un titre de la page, ex. `FR`) |
| `replace_section` | Remplace le contenu d'une seule section : les blocs sous un titre, jusqu'au titre suivant de même niveau ou de niveau supérieur. Le titre et le reste de la page ne changent pas ; un texte vide vide la section. Refusé si le titre est absent ou en double. | `page`, `section`, `markdown` |
| `replace_page` | Remplace tout le contenu d'une page (sans le titre ni les propriétés). Refusé si la page a changé depuis sa lecture. La réponse dit ce qui a disparu (voir « Ce qu'une réécriture fait perdre »). | `page`, `markdown`, `version` (donnée par `read_page`) |
| `rename_page` | Change le titre d'une page ; elle garde sa place et son chemin, les liens restent valables. | `page`, `title` |
| `delete_page` | Met une page à la corbeille, avec ses sous-pages et ses pièces jointes. Les liens vers elle ne mènent plus nulle part tant qu'elle y est. Refusé pour la page principale. Réponse : `title`, `pages` (nombre de pages mises à la corbeille), `trash_id`. | `page` |
| `restore_page` | Restaure une page mise à la corbeille, avec ses sous-pages : à sa place, ou sous la page principale si sa page parente n'existe plus. | `trash_id` (donné par `delete_page`) |
| `set_page_property` | Ajoute ou change une propriété texte d'une page (ex. `source`), ou la retire avec `value` à `null`. | `page`, `name`, `value` |
| `import_page` | Crée une page à partir d'une adresse : la source en propriété, et le contenu principal de la page (sans menus ni publicités) sous « Transcript ». Une adresse de PDF est importée comme un PDF. Si le wiki ne peut pas récupérer le contenu, la page est quand même créée et la réponse dit pourquoi (voir ci-dessous). Refusé (rien n'est créé) si une page voisine porte déjà ce titre, si l'adresse est invalide ou mène au réseau local, ou si ce n'est pas une page (image…). | `url`, `title`, `parent` (facultatif : la page principale par défaut) |
| `set_transcript` | Quand le wiki n'a pas pu récupérer le contenu : le texte lu par l'IA remplace la section « Transcript » de la page (ajoutée si absente), et la page reçoit la propriété `transcript: ia`. | `page`, `markdown` |
| `read_mindmap` | Lit une carte mentale : ses nœuds en arbre, chacun avec son chemin (`node` : `0` la première racine, `0.1` son deuxième enfant), son texte, sa note et sa couleur. | `page` |
| `create_mindmap` | Crée une carte mentale vide sous une page ; son lien s'ajoute à la fin de la page parente, ou de la section. | `parent`, `title`, `section` (facultatif) |
| `add_mindmap_node` | Ajoute un nœud : à la fin des enfants de `parent_node`, ou une nouvelle racine (placée sous la plus basse). Rend la carte et le chemin du nouveau nœud. | `page`, `text`, `parent_node`, `note`, `color` (facultatifs) |
| `update_mindmap_node` | Change le texte, la note ou la couleur d'un nœud (seulement ce qui est donné ; `""` retire la note ou la couleur). | `page`, `node`, `text`, `note`, `color` (facultatifs) |
| `move_mindmap_node` | Déplace un nœud avec sa branche : à la fin des enfants de `new_parent_node`, ou en racine. Refusé dans sa propre branche. | `page`, `node`, `new_parent_node` (facultatif) |
| `delete_mindmap_node` | Supprime un nœud avec sa branche. | `page`, `node` |
| `create_kanban` | Crée un tableau Kanban sous une page, avec trois colonnes (À faire, En cours, Fait) ; son lien s'ajoute à la fin de la page parente, ou de la section. | `parent`, `title`, `section` (facultatif) |
| `read_kanban` | Lit un tableau : ses colonnes dans l'ordre, chacune avec ses cartes dans l'ordre — `page` et `version` de la carte, titre, description, couleur, échéance, tags, avancement de chaque checklist (`done` / `total`), nombre de commentaires. Le texte entier d'une carte se lit avec `read_page`. | `board` |
| `add_kanban_card` | Ajoute une carte à la fin d'une colonne (une page sous le tableau, en une écriture). | `board`, `column` (son titre), `title`, et facultatifs `description`, `color` (rouge, orange, jaune, vert, cyan, violet), `due` (AAAA-MM-JJ), `tags` |
| `update_kanban_card` | Modifie une carte : seulement ce qui est donné. Sa colonne et sa place ne changent pas, ni ses checklists ni ses commentaires. | `card`, et au choix `title`, `description`, `color` (`""` : sans couleur), `due` (`""` : sans échéance), `tags` (la liste complète voulue ; `[]` : aucun tag) |
| `move_kanban_card` | Déplace une carte dans une colonne (la sienne pour la changer de place), à une place ; seules les cartes dont la place change sont réécrites. Rend le tableau. | `card`, `column` (son titre), `position` (facultatif : 1 en haut ; sans elle, en dernier) |
| `create_crm` | Crée un CRM vide sous une page ; son lien s'ajoute à la fin de la page parente, ou de la section. | `parent`, `title`, `section` (facultatif) |
| `read_crm` | Lit un CRM : ses entreprises, ses personnes (entreprise, fonction, nombre d'actions en cours), toutes ses actions (en cours d'abord, chacune avec sa page, son statut, sa personne, son sens (`direction`, vide : sans sens), sa couleur (`color`), ses tags (`tags`), son auteur, l'entreprise du moment, ses jours de retard `late_days` et `due_today`), le nombre d'actions en cours, en retard (`late_actions`) et à faire aujourd'hui (`due_today_actions`), et `today`. Une action en cours est en retard à partir du jour qui suit sa date ; jamais une action terminée ou annulée. | `crm` (la page du CRM) |
| `read_crm_person` | Lit une personne : ses champs, son entreprise et son parcours, ses notes, ses actions, les personnes au même e-mail (doublon possible). | `person` |
| `read_crm_company` | Lit une entreprise : ses champs, ses notes, ses personnes avec leurs 10 dernières actions, ses anciens contacts. | `company` |
| `create_crm_company` | Crée une entreprise dans un CRM. Refusé si une entreprise du CRM porte déjà ce nom. | `crm`, `title`, `fields` (facultatif : `site`, `secteur`, `adresse`, `telephone`) |
| `create_crm_person` | Crée une personne dans un CRM, dans une entreprise (sinon NODATA). Refusé si une personne du CRM porte déjà ce nom. | `crm`, `title`, `fields` (facultatif : `fonction`, `email`, `telephone`, `linkedin`), `company` (facultatif : la page d'une entreprise du CRM) |
| `change_crm_company` | Change une personne d'entreprise à une date ; son parcours garde l'ancienne, ses actions passées aussi. | `person`, `company` (la page d'une entreprise du CRM, ou `null` pour NODATA), `date` (facultatif : aujourd'hui) |
| `add_crm_action` | Ajoute une action à une personne (`person` : sa page ; la page du CRM lui-même pour une action **sans personne**, son entreprise est alors NODATA) : une page du dossier des actions, signée par la clé. Une action IN naît en TODO ; une action OUT au statut donné, Done par défaut ; une action sans sens au statut donné, TODO par défaut. | `person`, `title`, `direction` (facultatif : `IN`, elle vient vers nous ; `OUT`, nous allons vers elle ; sans lui, sans sens), `date` (facultatif : aujourd'hui, `AAAA-MM-JJ`), `status`, `channel` (`appel`, `e-mail`, `rendez-vous`, `courrier`, `salon`, `réseau social`, `autre`), `description`, `color` (une couleur des projets : `rouge`, `orange`, `jaune`, `vert`, `turquoise`, `bleu`, `violet`, `rose`, `marron`, `ardoise`), `tags` (une liste de mots courts, sans virgule) (facultatifs) |
| `update_crm_action` | Modifie une action : seulement ce qui est donné. Son auteur, sa personne et son entreprise ne changent pas ; son **rang** (la place choisie à la main dans la colonne du Kanban, propriété `rang`) non plus tant que son statut ne change pas, il est alors effacé. Ses checklists (cases à cocher, faites dans le wiki) et ses commentaires ne changent pas non plus ; la description n'en contient pas le texte. | `action`, et au choix `status` (un statut du CRM : `TODO`, ses étapes — `Progress` et `WaitingFor` par défaut, `read_crm` les donne dans `statuses` —, `Done`, `Cancel`), `title`, `date`, `channel`, `description`, `direction` (`""` : retire le sens), `color` (`""` : retire la couleur), `tags` (la liste complète voulue ; `[]` : aucun tag) |
| `move_page` | Range une page sous une autre page, avec ses sous-pages et ses pièces jointes ; son lien passe de l'ancienne page parente à la fin de la nouvelle, et tous les liens du workspace qui la concernent sont corrigés. Refusé pour la page principale, sous elle-même ou une de ses sous-pages, ou si le nom est déjà pris à la destination. | `page`, `parent` |
| `import_pdf` | Crée une page à partir de l'adresse d'un PDF : la source en propriété, le PDF joint sous « Raw », sa transcription en Markdown sous « Transcript ». La page est créée tout de suite ; la transcription arrive quelques instants plus tard (en arrière-plan) : relire la page pour l'obtenir. Seulement les PDF ; refusé si une page voisine porte déjà ce titre, ou si l'adresse mène au réseau local. | `url`, `title`, `parent` (facultatif : la page principale par défaut) |

Tous les outils sauf `list_workspaces` exigent aussi `workspace`. Les outils de lecture sont marqués « lecture seule » ; `replace_page`, `replace_section`, `delete_page` et `delete_mindmap_node` sont marqués « destructifs ».

**CRM** : les champs d'une fiche (fonction, e-mail, secteur…) se changent avec `set_page_property`, ses notes avec `replace_page` ; l'entreprise et le parcours d'une personne, les champs d'une action, seulement avec les outils du CRM (refusés dans `set_page_property`). Mettre une action ou une entreprise à la corbeille : `delete_page` (une entreprise : ses personnes passent à NODATA). Rien ne se supprime définitivement.

**Pages** : une page se désigne par son chemin dans le workspace, par exemple `accueil/architecture` (donné par `search_pages`, `get_page_tree` ou `read_page`).

**Liens vérifiés** : la réponse de `create_page`, `append_to_page` et `replace_page` contient aussi :

| Champ | Sens |
|---|---|
| `fixed_links` | liens écrits avec le chemin de la page dans le workspace, corrigés par le wiki : `written` (écrit), `fixed` (enregistré) |
| `broken_links` | liens vers des pages qui n'existent pas, enregistrés tels quels : à corriger |

**Ce qu'une réécriture fait perdre** : la réponse de `replace_page` et `replace_section` contient aussi :

| Champ | Sens |
|---|---|
| `removed_blocks` | début (80 caractères) des blocs qui ont disparu de la page, 20 au plus : vérifier que c'était voulu |
| `unlinked_children` | sous-pages qui étaient liées et ne le sont plus : le wiki les affiche en bas de la page ; remettre leur lien si ce n'était pas voulu |

**Diagnostic de lecture** : la réponse de `read_page` contient aussi :

| Champ | Sens |
|---|---|
| `links_to_fix` | liens écrits avec le chemin de la page dans le workspace, qui ne mènent nulle part : `written` (écrit), `fixed` (le bon lien). Réenregistrer la page (`replace_page`) les corrige. |
| `broken_links` | liens vers des pages qui n'existent pas |
| `unlinked_children` | sous-pages sans lien dans le contenu : le wiki les affiche en bas de la page ; ajouter leur lien à l'endroit voulu |

**Réponse de `import_page`** :

| Champ | Sens |
|---|---|
| `page`, `title` | la page créée |
| `content_imported` | `true` si le wiki a récupéré le contenu ; `false` sinon |
| `reason` | pourquoi, quand `content_imported` est `false` : page construite en JavaScript ou sans texte, connexion requise (401), site qui refuse les robots (403, 429, 503), page introuvable (404, 410), site injoignable |
| `pending` | `true` pour un PDF : sa transcription arrive quelques instants plus tard |

Quand `content_imported` est `false`, l'IA lit la page elle-même et donne son texte avec `set_transcript`.

**Pages construites en JavaScript** : si le navigateur du wiki est activé (`WIKI_IMPORT_NAVIGATEUR=1`, voir [installation.md](installation.md)), `import_page` les affiche et récupère leur texte ; sinon, elles reviennent avec `content_imported` à `false`.

**Origine du texte** : la propriété `transcript` vaut `wiki` quand le wiki a récupéré le texte lui-même (complet), `ia` quand une IA l'a fourni (souvent incomplet).

**Import d'une page web** : la page créée a cette forme :

```markdown
---
title: <titre>
source: <adresse>
transcript: wiki
---
## Transcript

<contenu principal de la page, en Markdown>
```

**Import de PDF** : la page créée a cette forme :

```markdown
---
title: <titre>
source: <adresse du PDF>
transcript: wiki
---
## Raw

[document.pdf](<page>/document.pdf)

## Transcript

<texte du PDF en Markdown ; « Transcription en cours… » tant qu'il n'est pas prêt>
```

Un PDF scanné (des images sans texte) donne « Aucun texte trouvé » : pas de reconnaissance de caractères.

**Cartes mentales** : une page dont `read_page` dit `mindmap: true` est une carte mentale. Son contenu n'est qu'une liste à puces : une puce de premier niveau par idée racine, les sous-puces pour ses enfants ; la note d'une idée (facultative, en Markdown) est une citation (`> …`) juste sous sa puce, avec le retrait de ses sous-puces ; sa couleur (facultative) est un commentaire au bout de sa puce : `<!-- couleur: rouge -->` (rouge, orange, jaune, vert, cyan ou violet). L'IA n'y écrit rien d'autre (ni titres, ni paragraphes, ni tableaux) et ne lui crée pas de sous-pages (refusé). La place des racines sur la carte est dans la propriété `racines`, gérée par le wiki : `set_page_property` la refuse. Plutôt que de réécrire la page, l'IA utilise les outils `*_mindmap*` : chaque opération ne touche qu'un nœud et renvoie la carte, avec les chemins à jour (ils changent quand un nœud est supprimé ou déplacé).

**Commentaires d'une action du CRM** : une action a, comme une carte de Kanban, des `#### Commentaires` (`- **auteur** · AAAA-MM-JJ HH:MM · texte`) après ses checklists. Écrite par `replace_page` ou `append_to_page`, le wiki signe et date lui-même chaque commentaire ajouté (auteur : le nom de la clé) ; l'IA modifie ou supprime les siens, pas ceux des autres (refusé).

**Tableaux Kanban** : une page dont `read_page` dit `kanban: true` est un tableau. Sa page donne ses colonnes (propriété `colonnes`) ; chaque carte est une sous-page du tableau (`get_page_tree` les donne), de type `kanban-carte`. Ses champs sont des propriétés de sa page, gérées par le tableau (non modifiables à la main) : `colonne`, `rang` (sa place dans la colonne), `couleur`, `echeance`, `tags`. Son texte : sa description, puis `#### Checklist : nom` suivi de cases `- [ ]` / `- [x]`, puis `#### Commentaires` suivi de `- **auteur** · AAAA-MM-JJ HH:MM · texte`. L'IA crée, lit et change les cartes avec les outils du Kanban (`create_kanban`, `read_kanban`, `add_kanban_card`, `update_kanban_card`, `move_kanban_card`) ; le texte d'une carte (checklists, commentaires) avec `replace_page` ou `append_to_page` (les champs de la carte restent). Le wiki signe et date lui-même chaque commentaire ajouté (auteur : le nom de la clé, « clé chatgpt »), quoi qu'écrive l'IA ; elle peut modifier ou supprimer les siens (la date reste), pas ceux des autres (refusé). On ne crée pas d'autre sous-page sous un tableau (refusé). Un ancien tableau, tout entier dans le Markdown de sa page (`## ` une colonne, `### ` une carte), est rangé en pages, une par carte, à sa première ouverture.

**Propriétés** : comme dans Obsidian, un nom et une valeur texte sur une ligne, enregistrés dans l'en-tête de la page. Les propriétés d'un autre genre (listes, dates…) sont lues mais ne se modifient pas.

## Essayer à la main

```sh
K=wiki_...                                 # la clé
U=https://<machine>.<tailnet>.ts.net/api/mcp
H='Accept: application/json, text/event-stream'

# Liste des outils
curl -s -X POST $U -H "Authorization: Bearer $K" -H 'Content-Type: application/json' -H "$H" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'

# Page principale d'un workspace de la clé et ses sous-pages (remplacer <workspace>)
curl -s -X POST $U -H "Authorization: Bearer $K" -H 'Content-Type: application/json' -H "$H" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_page_tree","arguments":{"workspace":"<workspace>"}}}'
```

## Brancher une IA

- **ChatGPT** : plugin relié au serveur MCP, voir [chatgpt.md](chatgpt.md). Après une évolution des outils, *Actualiser* le plugin.
- **Claude** et autres IA compatibles MCP : leur donner l'adresse du serveur et la clé (en-tête `Authorization: Bearer`, ou clé dans l'adresse).

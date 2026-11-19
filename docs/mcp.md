# Serveur MCP du wiki

Le wiki offre un **serveur MCP** : une IA compatible (plugin ChatGPT, Claude…) peut y chercher, lire et écrire des pages. Ce document décrit le serveur lui-même ; pour le brancher sur ChatGPT pas à pas, voir [chatgpt.md](chatgpt.md).

> Ce document est tenu à jour à **chaque évolution** du serveur MCP (outils, paramètres, règles, adresse, accès).

## Adresse et accès

| | |
|---|---|
| Adresse | `https://<machine>.<tailnet>.ts.net/api/mcp` (en local : `http://127.0.0.1:8090/api/mcp`) |
| Protocole | MCP en « Streamable HTTP », réponses JSON, sans session |
| Accès | une **clé d'API** (`uv run wiki-cle creer <nom> --workspace <ws>`) |

La clé se donne de l'une de ces deux façons :

- dans l'en-tête : `Authorization: Bearer <clé>` (à préférer) ;
- dans l'adresse, pour une IA qui ne sait pas envoyer d'en-tête : `…/api/mcp/<clé>`. Le wiki la masque dans son journal (`/api/mcp/•••`).

Sans clé valable : refus (« Connexion requise »).

## Règles

- **Un workspace par clé** : la clé ne voit que son workspace ; les autres sont « introuvables ». Le paramètre `workspace` des outils est donc facultatif : par défaut, celui de la clé.
- Les **consignes d'utilisation** sont envoyées par le serveur à la connexion : chercher puis lire avant de répondre, citer les pages, ne remplacer une page que sur demande, indiquer la **source** d'un contenu venu d'internet, et pour un PDF dont on a l'adresse, toujours `import_pdf` (jamais `create_page` avec un lien).
- Une erreur métier (page introuvable, titre déjà pris, page modifiée entre-temps…) revient à l'IA sous forme de message lisible.

## Outils

| Outil | Rôle | Paramètres |
|---|---|---|
| `search_pages` | Cherche les pages contenant tous les mots (sans tenir compte des majuscules ni des accents) ; meilleurs résultats d'abord, avec un extrait. | `query` |
| `get_page_tree` | Toutes les pages du workspace, dans l'ordre, avec leur profondeur. | — |
| `read_page` | Lit une page : titre, Markdown, version, chemin depuis la page principale, pages enfants, **propriétés**. | `page` |
| `create_page` | Crée une page sous une page existante ; son lien s'ajoute à la fin de la page parente. Contenu et propriétés sont écrits en même temps que la page. Refusé si une page voisine porte déjà ce titre. | `parent`, `title`, `markdown` (facultatif), `properties` (facultatif, ex. `{"source": "https://…"}`) |
| `append_to_page` | Ajoute du Markdown à la fin d'une page, sans toucher au reste. | `page`, `markdown` |
| `replace_page` | Remplace tout le contenu d'une page (sans le titre ni les propriétés). Refusé si la page a changé depuis sa lecture. | `page`, `markdown`, `version` (donnée par `read_page`) |
| `set_page_property` | Ajoute ou change une propriété texte d'une page (ex. `source`), ou la retire avec `value` à `null`. | `page`, `name`, `value` |
| `import_pdf` | Crée une page à partir de l'adresse d'un PDF : la source en propriété, le PDF joint sous « Raw », sa transcription en Markdown sous « Transcript ». La page est créée tout de suite ; la transcription arrive quelques instants plus tard (en arrière-plan) : relire la page pour l'obtenir. Seulement les PDF ; refusé si une page voisine porte déjà ce titre, ou si l'adresse mène au réseau local. | `url`, `title`, `parent` (facultatif : la page principale par défaut) |

Tous les outils acceptent aussi `workspace`, facultatif avec une clé d'API. Les outils de lecture sont marqués « lecture seule » ; `replace_page` est marqué « destructif ».

**Pages** : une page se désigne par son chemin dans le workspace, par exemple `accueil/architecture` (donné par `search_pages`, `get_page_tree` ou `read_page`).

**Import de PDF** : la page créée a cette forme :

```markdown
---
title: <titre>
source: <adresse du PDF>
---
## Raw

[document.pdf](<page>/document.pdf)

## Transcript

<texte du PDF en Markdown ; « Transcription en cours… » tant qu'il n'est pas prêt>
```

Un PDF scanné (des images sans texte) donne « Aucun texte trouvé » : pas de reconnaissance de caractères.

**Propriétés** : comme dans Obsidian, un nom et une valeur texte sur une ligne, enregistrés dans l'en-tête de la page. Les propriétés d'un autre genre (listes, dates…) sont lues mais ne se modifient pas.

## Essayer à la main

```sh
K=wiki_...                                 # la clé
U=https://<machine>.<tailnet>.ts.net/api/mcp
H='Accept: application/json, text/event-stream'

# Liste des outils
curl -s -X POST $U -H "Authorization: Bearer $K" -H 'Content-Type: application/json' -H "$H" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'

# Arborescence du workspace de la clé
curl -s -X POST $U -H "Authorization: Bearer $K" -H 'Content-Type: application/json' -H "$H" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_page_tree","arguments":{}}}'
```

## Brancher une IA

- **ChatGPT** : plugin relié au serveur MCP, voir [chatgpt.md](chatgpt.md). Après une évolution des outils, *Actualiser* le plugin.
- **Claude** et autres IA compatibles MCP : leur donner l'adresse du serveur et la clé (en-tête `Authorization: Bearer`, ou clé dans l'adresse).

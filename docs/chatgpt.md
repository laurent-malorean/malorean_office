# Brancher le wiki sur ChatGPT

> [!warning] Les GPT personnalisés disparaissent le 11 décembre 2026
> OpenAI les remplace par des **plugins**, et les actions d'un GPT ne passent pas dans le plugin. Le wiki se branche donc sur ChatGPT par un **plugin relié à son serveur MCP** (étapes 3 à 5). L'ancien GPT avec Actions est décrit en annexe, il ne marche que jusqu'au 11 décembre.

Un plugin ChatGPT appelle le **serveur MCP** du wiki : il peut chercher, lire, créer des pages et y écrire, **dans les workspaces de sa clé** (un ou plusieurs). Il faut trois choses : une **clé d'API**, un **tunnel** qui rend le wiki joignable depuis internet en HTTPS, et le **plugin** lui-même.

Prérequis : le wiki installé, avec son environnement virtuel rempli (voir [installation.md](installation.md)), un compte ChatGPT qui autorise le *mode développeur* (créer un plugin relié à son propre serveur MCP ; selon les sources, réservé aux offres Business / Entreprise ou ouvert aussi à Plus / Pro : vérifier dans les réglages, étape 3 ; d'après les informations relevées lors de la conception, l'offre Plus limiterait le plugin à la lecture), et Tailscale installé et connecté sur la machine du wiki, avec un compte administrateur du tailnet.

## 1. Créer la clé d'API

À la racine du projet :

```sh
uv run wiki-cle creer chatgpt --workspace exemple1 --workspace LDE-CONTEXT
```

Remplacer `exemple1`, `LDE-CONTEXT` par les noms des workspaces (le nom de leur dossier dans `workspaces/`) ; un seul suffit. Le **premier** sert quand ChatGPT ne précise pas le workspace. La clé ne donne accès qu'à ces workspaces : les autres n'existent pas pour elle, et elle ne peut pas en créer.

La clé (`wiki_…`) s'affiche **une seule fois** : copiez-la, elle servira à l'étape 4. Seuls le nom, les workspaces et l'empreinte de la clé sont gardés, dans `_SECRET/cles-api.txt` (hors de git). Relancer `creer` crée une nouvelle clé et rend l'ancienne inutilisable ; pour seulement changer les workspaces, utiliser `workspaces` (la clé ne change pas, le plugin n'est pas à reconfigurer).

```sh
uv run wiki-cle lister              # liste les clés et leurs workspaces
uv run wiki-cle workspaces chatgpt exemple1 LDE-CONTEXT flamenco   # change les workspaces, même clé
uv run wiki-cle supprimer chatgpt   # coupe l'accès de ChatGPT immédiatement
```

Une clé créée avant l'arrivée des workspaces par clé ne fonctionne plus : la recréer avec la commande ci-dessus, puis la recoller dans le plugin (étape 4).

## 2. Ouvrir le tunnel (Tailscale Funnel)

Le wiki écoute sur `127.0.0.1:8090` ; Funnel le publie sur une adresse HTTPS publique de la forme `https://<machine>.<tailnet>.ts.net`.

**Installer Tailscale sur le Raspberry Pi** (une seule fois) :

```sh
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up          # affiche un lien pour relier la machine au tailnet
```

Vérifier que la machine est bien reliée :

```sh
tailscale status           # doit afficher la machine avec son adresse 100.x.x.x, pas « Logged out. »
```

Sous Linux, les commandes `tailscale funnel` ci-dessous demandent `sudo`.

**Une seule fois** : autoriser Funnel et les certificats HTTPS sur le tailnet. Le plus simple est de lancer la commande ci-dessous : si ce n'est pas encore autorisé, elle affiche un lien ; l'ouvrir en tant qu'administrateur active les certificats HTTPS et Funnel pour la machine. (À la main, dans la console d'administration : *DNS* → activer MagicDNS et *HTTPS Certificates* ; *Access controls* → ajouter l'attribut `funnel` à la machine dans `nodeAttrs`.)

**Lancer le tunnel**, en arrière-plan (il reprend tout seul après un redémarrage) :

```sh
sudo tailscale funnel --bg 8090
```

Si elle répond seulement « Logged out. », la machine n'est pas (ou plus) reliée au tailnet : lancer `sudo tailscale up`, ouvrir le lien affiché pour se connecter, vérifier avec `tailscale status`, puis relancer la commande ci-dessus.

La commande affiche l'adresse publique. Pour la revoir ou arrêter le tunnel :

```sh
tailscale funnel status
sudo tailscale funnel --https=443 off
```

**Déclarer l'adresse publique au wiki** : ajouter dans le fichier `.env` à la racine du projet, puis relancer le wiki (`sudo systemctl restart wiki`, voir [installation.md](installation.md)) :

```sh
WIKI_PUBLIC_URL=https://<machine>.<tailnet>.ts.net
WIKI_SECURE_COOKIES=1
```

**Vérifier** dans un navigateur : `https://<machine>.<tailnet>.ts.net/` affiche l'écran de connexion du wiki.

**Vérifier la clé à travers le tunnel**, depuis n'importe quel ordinateur :

```sh
K=wiki_...                                         # la clé de l'étape 1
U=https://<machine>.<tailnet>.ts.net/api/mcp/$K
curl -s -X POST $U -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_page_tree","arguments":{"workspace":"<workspace>"}}}'
```

La réponse doit donner la page principale du workspace (un workspace de la clé, à mettre à la place de `<workspace>`) et ses sous-pages. « Connexion requise » : clé fausse ou supprimée, ou wiki pas encore mis à jour (le serveur MCP est arrivé avec l'étape 27 ; voir *Mettre à jour* dans [installation.md](installation.md)).

## 3. Activer le mode développeur dans ChatGPT

Sur chatgpt.com (navigateur, pas l'application mobile) : *Paramètres* → *Sécurité et connexion* (selon les versions : *Applications* → *Paramètres avancés*) → activer **Mode développeur**.

Si l'option n'existe pas, le compte ne permet pas de brancher un serveur MCP personnel : il faut une offre qui l'autorise (dans un espace Business / Entreprise, c'est l'administrateur qui l'active pour l'espace).

## 4. Créer le plugin

1. Ouvrir **chatgpt.com/plugins** → bouton **+** (créer).
2. **Nom** : Mon wiki. **Description** : « Mon wiki de documentation : chercher, lire et écrire des pages. »
3. **Adresse du serveur MCP** : `https://<machine>.<tailnet>.ts.net/api/mcp/<clé>`, avec la clé de l'étape 1 à la place de `<clé>`.
4. **Authentification** : *Aucune* (la clé est dans l'adresse). Si ChatGPT propose une authentification par clé d'API / *Bearer*, on peut aussi donner l'adresse sans la clé (`…/api/mcp`) et coller la clé dans ce champ.
5. Créer : ChatGPT interroge le serveur et affiche les outils trouvés : `search_pages`, `get_page_tree`, `read_page`, `create_page`, `append_to_page`, `replace_section`, `replace_page`, `rename_page`, `delete_page`, `restore_page`, `set_page_property`, `import_page`, `set_transcript`, `move_page`, `import_pdf`, `read_mindmap`, `create_mindmap`, `add_mindmap_node`, `update_mindmap_node`, `move_mindmap_node`, `delete_mindmap_node` (détail dans [mcp.md](mcp.md)). Installer le plugin.

Les consignes d'utilisation (chercher puis lire avant de répondre, ne remplacer une page que sur demande…) sont envoyées par le wiki lui-même : rien à coller.

La clé est dans l'adresse, mais le wiki la masque dans ses messages (`journalctl -u wiki` affiche `/api/mcp/•••`). Elle reste connue de ChatGPT : si elle fuit, la recréer (étape 1) et changer l'adresse du plugin. Quand ChatGPT propose l'authentification *Bearer*, la préférer.

Après une mise à jour du wiki qui change les outils, ouvrir le plugin dans chatgpt.com/plugins → **Actualiser**.

## 5. Essayer

Dans une conversation, taper `@` et choisir *Mon wiki* (ou l'activer depuis le bouton **+** de la zone de saisie), puis :

- « Quelle est l'organisation des pages du wiki ? »
- « Que dit le wiki sur la corbeille ? »
- « Cherche sur internet les nouveautés de Python 3.14 et crée une page qui les résume sous Architecture. »

À la première écriture, ChatGPT demande l'autorisation : choisir *Toujours autoriser* pour qu'il n'interrompe plus.

Le même serveur MCP fonctionne avec d'autres IA (Claude, par exemple) : leur donner la même adresse.

## En cas de souci

| Symptôme | Cause probable |
|---|---|
| ChatGPT ne trouve pas le serveur ou aucun outil | tunnel arrêté (`tailscale funnel status`), wiki arrêté, ou adresse sans `/api/mcp/<clé>` |
| « Connexion requise » / erreur 401 | clé mal collée, supprimée, créée sans workspace (ancienne clé), ou wiki pas mis à jour (pas de serveur MCP) |
| Pas d'option *Mode développeur* | l'offre ChatGPT ne permet pas les serveurs MCP personnels |
| « introuvable » sur un workspace | la clé ne donne pas accès à ce workspace (`uv run wiki-cle lister`, puis `wiki-cle workspaces` pour l'ajouter) |
| Outils anciens ou manquants après une mise à jour | *Actualiser* le plugin dans chatgpt.com/plugins |
| « existe déjà à cet endroit » | une page voisine porte déjà ce titre |
| « modifiée entre-temps » | la page a changé depuis sa lecture : la relire avant de la remplacer |

## Annexe : l'ancien GPT avec Actions (jusqu'au 11 décembre 2026)

Tant que les GPT existent et si le compte peut encore en créer : *Explorer les GPT* → *Créer* → *Configurer* → *Créer une action* → *Importer depuis une URL* : `https://<machine>.<tailnet>.ts.net/api/gpt/openapi.json` ; *Authentification* → *Clé API* → **Bearer** → la clé de l'étape 1. Le schéma n'annonce l'adresse du wiki que si `WIKI_PUBLIC_URL` est dans `.env` (voir étape 2). Ne pas utiliser *Migrer vers un plugin* : le plugin obtenu perd les actions ; créer plutôt le plugin des étapes 3 à 5.

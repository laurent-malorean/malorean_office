# Brancher le wiki sur ChatGPT

Un GPT personnalisé (« Mon wiki ») appelle le wiki par ses **Actions** : il peut chercher, lire, créer des pages et y écrire, **dans un seul workspace** : celui de sa clé. Pour brancher deux workspaces, créer deux clés et deux GPT. Il faut trois choses : une **clé d'API**, un **tunnel** qui rend le wiki joignable depuis internet en HTTPS, et le **GPT** lui-même.

Prérequis : le wiki installé, avec son environnement virtuel rempli (voir [installation.md](installation.md)), un abonnement ChatGPT qui permet de créer des GPT (Plus suffit), et Tailscale installé et connecté sur la machine du wiki, avec un compte administrateur du tailnet.

## 1. Créer la clé d'API

À la racine du projet :

```sh
uv run wiki-cle creer chatgpt --workspace exemple1
```

Remplacer `exemple1` par le nom du workspace (le nom de son dossier dans `workspaces/`). La clé ne donne accès qu'à ce workspace : les autres n'existent pas pour elle, et elle ne peut pas en créer.

La clé (`wiki_…`) s'affiche **une seule fois** : copiez-la, elle servira à l'étape 4. Seuls le nom, le workspace et l'empreinte de la clé sont gardés, dans `_SECRET/cles-api.txt` (hors de git). Relancer la commande crée une nouvelle clé (éventuellement pour un autre workspace) et rend l'ancienne inutilisable.

```sh
uv run wiki-cle lister              # liste les clés et leur workspace
uv run wiki-cle supprimer chatgpt   # coupe l'accès de ChatGPT immédiatement
```

Une clé créée avant l'arrivée des workspaces par clé ne fonctionne plus : la recréer avec la commande ci-dessus, puis la recoller dans le GPT (étape 4).

## 2. Ouvrir le tunnel (Tailscale Funnel)

Le wiki écoute sur `127.0.0.1:8090` ; Funnel le publie sur une adresse HTTPS publique de la forme `https://<machine>.<tailnet>.ts.net`.

**Installer Tailscale sur le Raspberry Pi** (une seule fois) :

```sh
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up          # affiche un lien pour relier la machine au tailnet
```

Sous Linux, les commandes `tailscale funnel` ci-dessous demandent `sudo`.

**Une seule fois** : autoriser Funnel et les certificats HTTPS sur le tailnet. Le plus simple est de lancer la commande ci-dessous : si ce n'est pas encore autorisé, elle affiche un lien ; l'ouvrir en tant qu'administrateur active les certificats HTTPS et Funnel pour la machine. (À la main, dans la console d'administration : *DNS* → activer MagicDNS et *HTTPS Certificates* ; *Access controls* → ajouter l'attribut `funnel` à la machine dans `nodeAttrs`.)

**Lancer le tunnel**, en arrière-plan (il reprend tout seul après un redémarrage) :

```sh
sudo tailscale funnel --bg 8090
```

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

**Vérifier** dans un navigateur :
- `https://<machine>.<tailnet>.ts.net/` affiche l'écran de connexion du wiki ;
- `https://<machine>.<tailnet>.ts.net/api/gpt/openapi.json` affiche la description de l'API, avec cette adresse dans `servers`.

## 3. Créer le GPT

Dans ChatGPT : *Explorer les GPT* → *Créer* → onglet *Configurer*.

- **Nom** : Mon wiki
- **Instructions** (à coller) :

  > Tu es l'assistant de mon wiki de documentation. Tu n'as accès qu'à un seul workspace : inutile de le préciser dans tes requêtes. Avant de répondre à une question sur le contenu du wiki, cherche (searchPages) puis lis les pages utiles (readPage), et cite les pages utilisées. Pour écrire : retrouve d'abord l'endroit avec searchPages ou getPageTree ; crée une nouvelle page avec createPage (sous la page la plus pertinente) ; complète une page existante avec appendToPage ; ne remplace une page entière (replacePage) que si je le demande, après l'avoir relue. Écris en Markdown clair, avec des titres (##). Si une opération est refusée parce qu'une page porte déjà ce titre ou a changé entre-temps, explique-le-moi au lieu de recommencer à l'aveugle.

- **Fonctionnalités** : cocher *Recherche sur le web* si le GPT doit chercher sur internet avant d'écrire.
- **Partage** : *Moi uniquement*.

## 4. Ajouter l'action

Toujours dans *Configurer*, tout en bas : *Créer une action*.

1. *Importer depuis une URL* : `https://<machine>.<tailnet>.ts.net/api/gpt/openapi.json`. Les sept opérations apparaissent : listWorkspaces, searchPages, getPageTree, readPage, createPage, appendToPage, replacePage.
2. *Authentification* → *Clé API* → type d'authentification **Bearer** → coller la clé de l'étape 1.
3. Enregistrer le GPT.

## 5. Essayer

- « Quelle est l'organisation des pages du wiki ? »
- « Que dit le wiki sur la corbeille ? »
- « Cherche sur internet les nouveautés de Python 3.14 et crée une page qui les résume sous Architecture. »

À la première écriture, ChatGPT demande l'autorisation : choisir *Toujours autoriser* pour qu'il n'interrompe plus.

## En cas de souci

| Symptôme | Cause probable |
|---|---|
| ChatGPT ne peut pas importer le schéma | tunnel arrêté (`tailscale funnel status`) ou wiki arrêté |
| Erreur 401 dans les actions | clé mal collée, supprimée, créée sans workspace (ancienne clé), ou type d'authentification autre que Bearer |
| « introuvable » sur un workspace | la clé donne accès à un autre workspace (`uv run wiki-cle lister`) |
| Les adresses du schéma ne sont pas les bonnes | `WIKI_PUBLIC_URL` absent ou faux dans `.env` (relancer le wiki après correction) |
| « existe déjà à cet endroit » | une page voisine porte déjà ce titre |
| « modifiée entre-temps » | la page a changé depuis sa lecture : la relire avant de la remplacer |

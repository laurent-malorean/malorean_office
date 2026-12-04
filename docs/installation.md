# Installer et lancer le wiki (Linux / Raspberry Pi OS)

Le projet est géré par **uv**, qui s'occupe de Python, de l'environnement virtuel (`.venv/`) et des dépendances. Rien d'autre à installer : pas de Python système, ni Docker, ni base de données.

Les commandes ci-dessous sont à taper sur le Raspberry Pi, en tant qu'utilisateur normal (pas root), sauf mention de `sudo`.

## 1. Installer uv (une seule fois)

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

uv s'installe dans `~/.local/bin/`. Pour que le terminal déjà ouvert le connaisse :

```sh
source $HOME/.local/bin/env
```

(Les terminaux ouverts ensuite le connaissent d'office.) Vérifier avec `uv --version`. Si la réponse est « uv: command not found », vérifier que `~/.local/bin/uv` existe ; sinon, relancer l'installation.

## 2. Récupérer le projet

Le dossier `_SECRET/` et le fichier `.env` ne sont pas dans git : c'est voulu. Sur le Raspberry Pi, on recrée les comptes et les clés plutôt que de les copier.

Depuis une version publiée (page **Releases** du dépôt ; remplacer `v0.1.0` par la dernière) :

```sh
git clone --branch v0.1.0 --depth 1 https://github.com/laurent-malorean/malorean_office.git ~/wiki
```

Ou, pendant le développement, depuis le Mac, avec `pi` l'utilisateur et `raspberrypi` le nom de la machine :

```sh
rsync -a --exclude .venv --exclude _SECRET --exclude .env ./ pi@raspberrypi:~/wiki/
```

## 3. Remplir l'environnement virtuel

Dans le dossier du projet sur le Raspberry Pi (`cd ~/wiki`) :

```sh
uv sync --no-dev
```

Cette commande crée `.venv/` avec Python 3.13, téléchargé par uv : celui du système n'est pas utilisé. Elle y installe ensuite les dépendances du wiki, aux versions exactes fixées dans `uv.lock`. `--no-dev` laisse de côté les outils de test, inutiles sur le serveur.

La relancer après chaque mise à jour du code. Si tout est déjà à jour, elle ne fait rien.

## 4. Créer un compte

```sh
uv run wiki-compte ajouter laurent
```

Voir [connexion.md](connexion.md). Pour ChatGPT, créer aussi la clé : voir [chatgpt.md](chatgpt.md).

## 5. Lancer le wiki

À la main, pour essayer :

```sh
uv run wiki
```

Le wiki écoute sur http://127.0.0.1:8090, c'est-à-dire seulement sur la machine elle-même. Tailscale Funnel le publie ensuite sur internet (voir [chatgpt.md](chatgpt.md)).

Pour l'ouvrir aussi depuis les autres machines du réseau local (par exemple http://malorean.local:8090), ajouter dans le fichier `.env` du projet, puis relancer le wiki :

```sh
WIKI_HOST=::
```

`::` accepte l'IPv4 et l'IPv6 (Tailscale Funnel passe par l'IPv4, les navigateurs souvent par l'IPv6). Avec `0.0.0.0` (IPv4 seulement), une machine qui joint malorean en IPv6 n'obtient aucune réponse.

Une fois `WIKI_SECURE_COOKIES=1` ajouté pour Tailscale Funnel, la connexion ne marche plus qu'en HTTPS, donc par l'adresse en `.ts.net` : le navigateur refuse le cookie de session sur une adresse en `http://`.

Les pages hors connexion ne marchent aussi que par l'adresse en `.ts.net` : ouvrir le wiki par une autre adresse (nom de la machine, adresse en chiffres) ne permet pas d'en garder, et sans réseau il faut retaper cette même adresse pour les retrouver.

## 6. Le lancer au démarrage (service systemd)

Pour que le wiki tourne en permanence et redémarre tout seul (après une coupure de courant, un plantage…), créer le fichier `/etc/systemd/system/wiki.service`. Remplacer `pi` par le nom de l'utilisateur, et `/home/pi/wiki` par le dossier du projet :

```ini
[Unit]
Description=Wiki
After=network-online.target
Wants=network-online.target

[Service]
User=pi
WorkingDirectory=/home/pi/wiki
ExecStart=/home/pi/.local/bin/uv run --no-dev wiki
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Puis :

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now wiki     # démarre maintenant et à chaque démarrage
```

Ensuite :

```sh
systemctl status wiki                # est-il lancé ?
journalctl -u wiki -f                # ses messages, en direct
sudo systemctl restart wiki          # après une mise à jour du code ou du .env
```

## Import de PDF : choisir le mode de transcription

Par défaut, le wiki transcrit les PDF en **mode léger** (~200 Mo de mémoire au plus, mesuré sur un PDF de 15 pages ; peu de titres retrouvés). Le **mode avec modèle de mise en page** retrouve bien mieux les titres mais demande ~500 Mo : sur un Raspberry Pi 3 (1 Go), il peut manquer de mémoire.

Pour mesurer sur la machine elle-même, avec un PDF de test (`test.pdf` dans le dossier du projet) :

```sh
for m in False True; do uv run python -W ignore -c "
import time, resource, pymupdf, pymupdf4llm
pymupdf4llm.use_layout($m); t = time.time()
md = pymupdf4llm.to_markdown(pymupdf.open('test.pdf'), show_progress=False, **({'use_ocr': False} if $m else {}))
print('modèle=$m : %.1f s, mémoire max %.0f Mo' % (time.time() - t, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))
"; done
```

Si le mode avec modèle tient confortablement, l'activer dans `.env` puis relancer le wiki :

```sh
WIKI_PDF_LAYOUT=1
```

## Import des pages web construites en JavaScript (navigateur)

Certaines pages web n'envoient pas leur texte : c'est un programme (JavaScript) qui l'affiche dans le navigateur. Par défaut, le wiki ne les récupère pas (la page est créée sans contenu, et ChatGPT peut fournir le texte). Avec un **navigateur sans écran**, le wiki les affiche et en récupère le texte. Il ne sert que pour ces pages : les autres sont importées comme d'habitude.

La bibliothèque est installée d'office par `uv sync` ; le navigateur, lui, s'installe à part (une seule fois, ~200 Mo ; `--with-deps` installe aussi les bibliothèques système dont il a besoin, d'où le mot de passe `sudo`) :

```sh
uv run playwright install --with-deps --only-shell chromium
```

Puis l'activer dans `.env` et relancer le wiki :

```sh
WIKI_IMPORT_NAVIGATEUR=1
```

Mémoire mesurée (Mac) : ~450 à 650 Mo le temps d'un import (~1 à 3 s), rendus ensuite ; rien quand il ne sert pas. **Trop pour un Raspberry Pi 3** (1 Go) : le laisser désactivé. Pour le désactiver : retirer la ligne (ou `WIKI_IMPORT_NAVIGATEUR=0`) et relancer.

## Historique des pages

Le wiki garde l'historique de chaque workspace dans git : `git` doit être installé sur la machine (`git --version`, sinon `sudo apt install git`). Rien à configurer : le dépôt de chaque workspace est créé à la première modification (ou repris s'il existe déjà).

Si une sauvegarde par cron (`git add -A && git commit` toutes les 5 minutes) avait été mise en place avant, elle peut rester (elle complète) ou être retirée : `crontab -e`, supprimer la ligne.

## Mettre à jour

Installé depuis une version publiée : les pages, les comptes, les clés et `.env` ne sont pas suivis par git, la mise à jour ne les touche pas. Lire d'abord les notes de la version (migration éventuelle : [migration.md](migration.md)), puis, sur le Raspberry Pi :

```sh
cd ~/wiki
git fetch --depth 1 origin tag v0.2.0
git checkout v0.2.0
uv sync --no-dev
sudo systemctl restart wiki
```

Installé par copie depuis le Mac : recopier le projet, **sans écraser les pages** écrites sur le Raspberry Pi :

```sh
rsync -a --exclude .venv --exclude _SECRET --exclude .env --exclude workspaces ./ pi@raspberrypi:~/wiki/
```

Puis, sur le Raspberry Pi :

```sh
uv sync --no-dev
sudo systemctl restart wiki
```

## Développer et tester (sur le Mac)

```sh
uv sync                                    # avec les outils de test
uv run uvicorn wiki.main:build_app --factory --reload --reload-dir src --port 8090
uv run playwright install chromium         # une seule fois, pour les tests dans le navigateur
uv run pytest                              # tous les tests
uv run pytest -m "not navigateur"          # sans les tests dans le navigateur
git config core.hooksPath .githooks       # une fois : contrôles avant chaque commit (analyse du code, tests rapides)
WIKI_NAVIGATEUR=1 git commit …            # ce commit : aussi les tests dans le navigateur (environ 1 min 15 de plus)
git config wiki.navigateur true           # cette machine : toujours aussi les tests dans le navigateur
node --test tests/interface/*.test.mjs     # tests de la logique de l'interface seuls (aussi joués par pytest)
uv run pytest -m charge                    # tests de charge (10 000 pages générées ; WIKI_CHARGE_PAGES pour changer)
```

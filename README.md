# Wiki

Wiki personnel auto-hébergé : pages Markdown organisées en workspaces, édition par blocs, Kanban, cartes mentales, CRM, historique git de chaque workspace, import de pages web et de PDF, serveur MCP pour les IA. Pensé pour tourner sur un Raspberry Pi.

Les pages restent de simples fichiers Markdown, lisibles et modifiables sans le wiki.

## Démarrage rapide (Linux / Raspberry Pi OS)

Prérequis : `git` et `curl`. Tout le reste (Python, dépendances) est installé par uv, dans le dossier du projet.

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh        # uv, une seule fois
source $HOME/.local/bin/env

git clone --branch v0.1.0 --depth 1 https://github.com/laurent-malorean/malorean_office.git ~/wiki
cd ~/wiki
uv sync --no-dev                                       # environnement et dépendances

uv run wiki-compte ajouter <nom>                       # premier compte (demande le mot de passe)
uv run wiki                                            # lance le wiki
```

Ouvrir http://127.0.0.1:8090 sur la machine et se connecter avec ce compte.

Remplacer `v0.1.0` par la dernière version publiée (page **Releases** du dépôt).

## Installer comme service (démarrage automatique)

Pour que le wiki démarre avec la machine et redémarre seul après un plantage, créer `/etc/systemd/system/wiki.service` ; remplacer `pi` par le nom de l'utilisateur :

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
systemctl status wiki                # est-il lancé ?
journalctl -u wiki -f                # ses messages, en direct
```

## Mettre à jour

Les pages (`workspaces/`), les comptes et les clés (`_SECRET/`) et les réglages (`.env`) ne sont pas suivis par git : une mise à jour ne les touche pas.

```sh
cd ~/wiki
git fetch --depth 1 origin tag v0.2.0
git checkout v0.2.0
uv sync --no-dev
sudo systemctl restart wiki
```

Avant de mettre à jour, lire les notes de la version : si elles annoncent une migration des données, suivre [docs/migration.md](docs/migration.md).

## Aller plus loin

- [docs/installation.md](docs/installation.md) : installation détaillée, réglages (`.env`), ouverture au réseau local, import de PDF et de pages web, historique.
- [docs/connexion.md](docs/connexion.md) : comptes et sessions.
- [docs/mcp.md](docs/mcp.md) : serveur MCP pour les IA (clés d'API, outils).
- [docs/chatgpt.md](docs/chatgpt.md) : brancher ChatGPT et publier le wiki par Tailscale Funnel.
- [docs/migration.md](docs/migration.md) : migrer une instance en production.

## Licence et marque

Le code est sous licence [GNU AGPL-3.0 ou version ultérieure](LICENSE) : chacun peut l'utiliser, l'étudier, le modifier et le redistribuer, à condition que toute version modifiée et distribuée, y compris offerte comme service en ligne, reste sous la même licence avec son code source.

Le nom « MALOREAN » n'est pas couvert par cette licence et reste la propriété de son auteur. Une version dérivée distribuée doit porter un autre nom.

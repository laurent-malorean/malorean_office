# Migrer une instance en production

1. Arrêter le wiki (Ctrl+C dans la session tmux).
2. Sauvegarder les données :
   ```sh
   tar czf ~/wiki-sauvegarde-$(date +%Y%m%d-%H%M).tgz -C ~/wiki workspaces _SECRET .env
   ```
3. Copier le code depuis le Mac, sans les données :
   ```sh
   rsync -a src web pyproject.toml uv.lock lde@malorean.local:~/wiki/
   ```
4. Sur le Pi : `cd ~/wiki && uv sync --no-dev`
5. Lancer la migration des données, si la version en demande une.
6. Redémarrer : `uv run --no-dev wiki`
7. Si les outils ont changé : actualiser le plugin ChatGPT.

En cas de problème : remettre la sauvegarde (`tar xzf ~/wiki-sauvegarde-….tgz -C ~/wiki`) et l'ancien code.

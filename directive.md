# Directives du projet

Règles à respecter par toute personne ou IA qui fait évoluer le wiki.

- **TDD** : on écrit le test d'abord, on le voit échouer, puis on code jusqu'à le voir passer (détail dans `CLAUDE.md`).

- **Documentation MCP** : `docs/mcp.md` décrit le serveur MCP (adresse, accès, règles, outils et paramètres). Elle est mise à jour **à chaque évolution** du serveur MCP, dans le même commit que l'évolution.

- **Migration** : `docs/migration.md` donne la procédure pour migrer une instance en production. Il est mis à jour **à chaque évolution** qui change le format des données ou demande une action en production, dans le même commit que l'évolution.

# Directives du projet

Règles à respecter par toute personne ou IA qui fait évoluer le wiki.

- **TDD** : on écrit le test d'abord, on le voit échouer, puis on code jusqu'à le voir passer (détail dans `CLAUDE.md`).

- **Documentation MCP** : `docs/mcp.md` décrit le serveur MCP (adresse, accès, règles, outils et paramètres). Elle est mise à jour **à chaque évolution** du serveur MCP, dans le même commit que l'évolution.

- **Découper par intention** : une donnée gardée (mémoire, index, fichier) sert un besoin et ne contient que ce qu'il lit. Pas de structure « à tout faire » partagée par plusieurs besoins : choisir une page par son titre lit les titres, pas le texte ; la recherche lit le texte. Avant d'ajouter un champ à une structure existante, vérifier que tous ceux qui la lisent en ont besoin ; sinon, une structure à part.

- **Workspaces indépendants** : rien n'est partagé entre deux workspaces, ni la mémoire, ni ses limites, ni ses fichiers. Un gros workspace ne doit jamais ralentir ou vider la mémoire d'un petit.

- **Migration** : `docs/migration.md` donne la procédure pour migrer une instance en production. Il est mis à jour **à chaque évolution** qui change le format des données ou demande une action en production, dans le même commit que l'évolution.

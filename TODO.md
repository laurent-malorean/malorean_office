# TODO

Suivi des étapes restantes, coché au fur et à mesure. Détail et décisions : `spec/etapes.md`.

## Compléments

- [ ] Cartes mentales : branches des deux côtés de la racine, recherche dans la carte, flèches du clavier, boutons + enfant / + frère sur écran tactile, liste ↔ carte

## Audit d'ingénierie (décembre 2026) — priorités

Retenu de l'audit du 4 décembre 2026 (révision 4baaaad). La sauvegarde n'en fait pas partie : une autre machine vient chercher les données sur le Pi. Chaque tâche se traite en TDD.

- [ ] Cloisonnement physique des workspaces : un fichier lu, écrit, déplacé ou supprimé dans un workspace doit être dans le dossier de ce workspace, pas seulement dans le dossier général des données (aujourd'hui `_is_inside_root` compare au dossier général : un lien symbolique d'un workspace vers un autre passe). Une seule fonction de résolution des chemins pour toutes les opérations (pages, pièces jointes, CRM, corbeille, historique, index, fichiers temporaires) ; tests avec deux workspaces A et B : liens symboliques, liens cassés, dossiers et pièces jointes redirigés ; à chaque refus, rien de modifié et rien de B révélé
- [ ] Intégration continue sur GitHub : à chaque envoi, rejouer le contrôle avant commit (analyse du code, tests rapides, tests de l'interface `node --test`), les tests dans le navigateur et un audit des dépendances sur les versions de `uv.lock` ; droits en lecture seule, aucun secret, aucun accès au Pi ; un test sauté est signalé, pas compté réussi
- [ ] Imports PDF bornés : taille maximale, nombre de pages, durée d'extraction ; PDF corrompu ou chiffré refusé avec un message clair ; fichiers temporaires nettoyés
- [ ] File des imports bornée : la file d'attente des traitements en arrière-plan n'a pas de limite ; fixer un nombre maximal d'imports en attente et refuser au-delà
- [ ] Import par navigateur automatisé : il reste désactivé par défaut tant que le DNS rebinding n'est pas empêché (le navigateur résout lui-même l'adresse après notre vérification) ; le noter comme limite dans `docs/installation.md`

## Audit d'ingénierie — plus tard

À découper en tâches le moment venu.

- [ ] Registre des invariants métier : pour chacun, la règle qui le garantit, les voies d'entrée (interface, HTTP, MCP, imports) et les tests
- [ ] Clés d'API limitées par type d'opération (lecture seule, écriture, suppression, import) : modèle à valider avant tout code
- [ ] Observabilité : journal technique structuré, état des imports (en attente, en cours, terminé, échoué, interrompu), rapport de diagnostic sans secret ni contenu
- [ ] Tests de mutation sur un petit périmètre critique (autorisations, versions, cloisonnement) avant toute campagne plus large

## Qualité du code

Audit du 28 octobre 2026 ; règles dans `spec/code.md`, vocabulaire dans `docs/ontology.md`. Chaque écart se traite en TDD.

- [ ] 11. Réduire les 18 fonctions JavaScript de plus de 60 lignes (`JS_TOLERATED` dans `tests/architecture.py`) : `attachBlockEditor` (406), `attachMindMap` (387), `edit` (303), `attachKanban` (155), `createPageTools` (133)… ; à chaque réduction, retirer l'entrée de la liste (le contrôle les fige à leur longueur)

## CRM — projets

Détail : `spec/crm.md` (§ 1.6, § 2.0).

- [ ] 55. Projets — outils MCP pour les IA (créer un projet, rattacher une action) ; `docs/mcp.md` à jour dans le même commit

## Dictée vocale

Saisir à la voix dans les champs de texte (description d'une action CRM, notes, carte et commentaires Kanban, Markdown d'une page, bloc de page) ; sur Mac, iPhone et iPad, dans Safari comme depuis l'écran d'accueil. Premier moteur : la reconnaissance du navigateur, texte en direct. Essai : `poc/` (non commité).

- [ ] Essai réel avant toute mise en production : la dictée sur iPhone et iPad (Safari, puis depuis l'écran d'accueil), sur le Mac en HTTPS local (`docs/lancer.md`, « Essayer le wiki depuis un téléphone »)
- [ ] Essai réel : sur iPhone (Safari), « rien, aucun texte » ; sur Mac Safari, « La dictée s'est arrêtée (aborted) » ; Firefox : pas de bouton (pas de reconnaissance vocale). Déployer `web/` sur le Pi, réessayer, et lire la ligne d'état et le texte de l'erreur
- [ ] 14. Whisper sur le Pi (moteur serveur), pour les navigateurs où la reconnaissance du navigateur manque (Firefox) ou échoue (Safari) ; à mesurer d'abord sur le Pi, avec une dictée réelle en français (le script d'essai a été supprimé du dépôt : à refaire)

## CRM iso avec MALOREAN_NOTES

Contrat : `docs/format-crm.md` ; exemple commun : `tests/fixtures/crm-iso/`.

- [ ] Plus tard : liens entrants des notes liées (une note montre les actions qui la listent en notes liées) et recherche globale du wiki dans les notes liées, les commentaires et les tags des actions

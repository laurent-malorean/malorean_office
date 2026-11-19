# Qualité du code — bonnes pratiques

Le guide pour garder le code propre. Vocabulaire : `docs/ontology.md`. Architecture : `spec/technique/architecture.md`. Chaque règle dit **comment on la vérifie** ; une règle sans vérification est un vœu.

Les seuils ci-dessous sont des **cibles**. Un dépassement existant est suivi dans `TODO.md` (« Qualité du code ») ; on ne l'aggrave pas, et on le réduit quand on touche au code concerné.

---

## 1. Architecture en couches

| Couche | Rôle | N'importe que |
|---|---|---|
| `domain` | Règles pures du wiki | `domain` |
| `application` | Cas d'usage, ports | `domain`, `application` |
| `api` | Adaptateur HTTP et MCP | `application`, `domain`, `api` |
| `infrastructure` | Adaptateurs de sortie (fichiers, git, réseau) | `application`, `domain`, `infrastructure` |
| `main.py` | Assemblage : seul endroit qui connaît toutes les couches | tout |

- **Sens des dépendances** : jamais à l'envers. `api` n'importe jamais `infrastructure` ; `domain` et `application` n'importent jamais `api` ni `infrastructure`. *Vérifié par : un test d'architecture (voir TODO).*
- **Assemblage** : on crée et on relie les objets dans `main.py` seulement.

## 2. Séparation des responsabilités

- **Domaine pur** : pas de fichier, de réseau, d'horloge, d'aléa, de journal. Seulement des données immuables (`dataclass(frozen=True)`) et des fonctions qui rendent une nouvelle valeur. Une règle qui change le comportement du wiki vit ici.
- **Application = intentions** : une classe par intention, nommée par un verbe (`AddAction`, `ChangeCompany`). Elle lit via les ports, applique les règles du domaine, écrit via les ports. Elle ne sait rien de HTTP, de JSON, ni de fichiers.
- **API mince** : une route ou un outil MCP fait trois choses : lire la requête, appeler **un** cas d'usage, mettre la réponse en forme. Pas de règle métier, pas de calcul sur les données, pas d'accès direct au dépôt. Si l'API calcule quelque chose qu'un autre adaptateur devrait refaire, ce calcul est un cas d'usage.
- **Une règle, un endroit** : l'interface web et le MCP appellent les mêmes cas d'usage. Pas de seconde implémentation d'une règle dans un adaptateur.
- **Infrastructure** : implémente les ports, rien d'autre. Elle ne décide d'aucune règle.
- **Ports petits** : un port par rôle (`Trash`, `History`, `PageLinks`…). Un cas d'usage ne dépend que des rôles qu'il utilise ; le dépôt complet n'est qu'une composition de rôles.

## 3. Découpage par intention des données gardées

Une donnée gardée (mémoire, index, fichier) sert un besoin et ne contient que ce qu'il lit. Pas de structure « à tout faire » partagée. Voir `directive.md`.

## 4. Code propre

- **Nommer avec l'ontologie** : les mots de `docs/ontology.md`, partout. Pas de synonyme, pas de mot pour deux choses.
- **Fonctions courtes** : 60 lignes au plus ; complexité (branches) 10 au plus ; 6 paramètres au plus (sans `self`). Au-delà : regrouper les paramètres dans un objet (`NewAction`, `Action`), ou découper. Seule exception : l'outil MCP ou la route dont les paramètres sont le contrat lu par l'IA ou le client, marqué `noqa` avec sa raison. *Vérifié avant chaque commit par `ruff` (C901, PLR0912, PLR0913 ; limites dans `pyproject.toml`) et par le test d'architecture (60 lignes).* *Les fonctions JavaScript de `web/` : même limite de 60 lignes, vérifiée par `tests/test_architecture.py` ; les 18 qui la dépassaient avant ce contrôle sont figées à leur longueur (`JS_TOLERATED` dans `tests/architecture.py`, suivies dans `TODO.md`) : elles ne grandissent pas, et on les réduit en y touchant.*
- **Fichiers** : 400 lignes visées, 600 au plus ; au-delà, découper par sujet. *Vérifié par : test d'architecture (600 lignes, Python et JavaScript).* Six fichiers sont entre 400 et 600 lignes (`application/crm.py`, `api/schemas.py`, `application/ports.py`, `domain/model.py`, `web/block-editor.js`, `web/mindmap.js`) : on les découpe quand on y touche.
- **Assemblages** (routes, outils MCP) : une fonction par sujet (`attachment_routes`, `crm_routes`), pas une fonction géante qui déclare tout.
- **Immutabilité** : les objets du domaine ne se modifient pas ; on en fabrique un nouveau.
- **Pas de valeur magique** : un nom pour chaque seuil, statut ou chaîne qui porte un sens.
- **Pas de code mort** : une fonction, un import, une variable non utilisés sont supprimés. *Vérifié par : `ruff --select F` au pré-commit.*
- **Commentaires** : disent **pourquoi** et **l'intention**, pas ce que fait la ligne. Une docstring décrit ce qu'on obtient, dans le vocabulaire de l'ontologie.
- **Pas de duplication** : la même règle écrite deux fois sera un jour écrite différemment.
- **Typage** : annotations sur toute signature publique ; un `# type: ignore` ou `# noqa` porte sa raison.

## 5. Erreurs

- **Erreurs métier typées** : une classe d'erreur par cas (`AlreadyExists`, `VersionConflict`, `PageNotFound`…), levée par le domaine ou l'application, traduite en réponse **à un seul endroit** de l'API.
- **Pas d'erreur avalée en silence** : un `except Exception`, `BaseException` ou sans type doit relever l'erreur (`raise`, après avoir nettoyé), la journaliser (`log.exception`…), ou porter sa raison (`# noqa: BLE001 — …`, pour une frontière qui écrit l'échec ailleurs, par exemple dans la page). *Vérifié par : `tests/test_architecture.py`.*
- **Nettoyer en cas d'échec** : une écriture ratée ne laisse pas de demi-état (fichier temporaire puis remplacement, geste noté puis terminé).
- **Message lisible** : l'erreur dit ce qui s'est passé et ce qu'on peut faire, pour une personne ou une IA.

## 6. Temps, aléa, environnement

- **L'horloge est injectée** : un cas d'usage la reçoit (port `Clock`, `application/clock.py` pour celle de la machine, qui est son défaut) et ne lit jamais l'heure ailleurs (`today()`, `now()`) ; ni le domaine ni l'API non plus. Un test passe une horloge arrêtée (`FixedClock`). Même règle pour l'aléa et les identifiants.
- **Configuration** : lue une fois, dans `main.py`, puis passée aux objets.

## 7. Tests

- **TDD** : voir `CLAUDE.md`.
- **Un test par comportement**, nommé par ce qu'il garantit, dans le vocabulaire de l'ontologie.
- **Couche par couche** : domaine sans rien ; application avec le faux stockage en mémoire (`tests/fakes.py`) ; API avec le vrai assemblage ; navigateur pour l'écran.
- **Le faux et le vrai se ressemblent** : `tests/contract/` joue les mêmes tests sur le faux et sur le stockage de fichiers.
- **Logique de l'interface hors du navigateur** : calculs et règles dans un module testé sans écran (`tests/interface/`).
- **Données figées** : les tests ne touchent jamais aux pages en cours d'écriture.
- **Pas de test qui dépend de l'heure, de l'ordre ou du réseau.**

## 8. Interface (web/)

- Un module = un sujet, avec ses éléments de page cherchés une fois. Un fichier qui dépasse 400 lignes se découpe : `app.js` n'assemble que la connexion, l'affichage d'une page et la navigation ; le reste est dans `shell.js`, `sidebar.js`, `sidebar-tree.js`, `outline.js`, `page-tools.js`, `trash-view.js`, `offline-ui.js`.
- Ce qui ne touche pas à l'écran (calculs, règles, modèles) va dans un module à part, testé sans navigateur.
- Aucune règle métier propre à l'interface : elle appelle l'API.

## 9. Documentation vivante

- **Ontologie d'abord** (`docs/ontology.md`), puis le test, puis le code.
- Spécification technique (`spec/technique/`) et spécification fonctionnelle à jour dans le même commit que l'évolution.
- `docs/mcp.md` à jour à chaque évolution du MCP ; `docs/migration.md` à chaque changement de format ou action en production (voir `directive.md`).
- Un rapport d'audit (`docs/rapport_archi.md`) est daté ; quand le code change, on le refait au lieu de le croire.

## 10. Performance et charge

- Cible : **5 utilisateurs simultanés, 100 000 pages par workspace**.
- Rien ne parcourt tout un workspace à chaque requête : un index, un cache, ou une lecture d'un niveau à la fois.
- Une évolution qui touche la lecture de beaucoup de pages passe par le test de charge (`-m charge`). On mesure, on n'estime pas.

## 11. Sécurité

- Tout ce qui vient du dehors est validé à la frontière (API, MCP, import, nom de fichier, adresse).
- Une IA n'a jamais de suppression définitive, et ne voit que les workspaces de sa clé.
- Aucun secret dans le code ni dans l'historique ; ils vivent dans `_SECRET/` et `.env`.

## 12. Contrôles automatiques

| Quand | Quoi |
|---|---|
| Avant chaque commit | `ruff` (noms inutilisés ; complexité, branches, paramètres), tests rapides (`.githooks/pre-commit`), dont le test d'architecture : sens des dépendances, erreurs avalées en silence, 60 lignes par fonction |
| Avant de livrer | tests navigateur (`-m navigateur`), tests de charge si la lecture a changé |

Un nouveau dépassement qui passerait les contrôles est un défaut des contrôles : on les complète.

# Wiki — consignes pour Claude

## Ontologie d'abord

`docs/ontology.md` définit le vocabulaire du projet : ce que chaque mot désigne, et le nom qu'il porte dans le code.

- Avant toute évolution qui crée, renomme ou précise un concept, **mettre à jour `docs/ontology.md` en premier**, avant le test et avant le code.
- Utiliser dans le code, les tests, les specs et l'interface **les mots de l'ontologie**, sans synonyme.
- Un mot qui désigne deux choses, ou deux mots pour une chose : le noter dans la section « Mots à ne pas confondre » et le résoudre.

## Qualité du code

`spec/code.md` est le guide de qualité : couches, séparation des responsabilités, API mince, domaine pur, fonctions courtes, erreurs, horloge injectée, tests. Le lire avant d'écrire du code, et le respecter. Un écart existant est suivi dans `TODO.md` (« Qualité du code ») ; on ne l'aggrave pas.

## On code en TDD

Pour toute évolution du code, dans cet ordre, sans sauter d'étape :

0. mettre à jour `docs/ontology.md` si un concept change (voir plus haut) ;
1. écrire le test qui décrit le comportement attendu ;
2. le lancer et **le voir échouer** (pour la bonne raison) ;
3. écrire le code minimal qui le fait passer ;
4. le relancer et le voir passer, puis relancer toute la suite ;
5. nettoyer si besoin, tests toujours verts ;
6. commiter : **un commit à chaque tâche terminée de la liste en cours dans `TODO.md`** (tâche cochée dans le même commit).

Pas de code de production sans test qui l'a demandé d'abord.

## Directives du projet

@directive.md

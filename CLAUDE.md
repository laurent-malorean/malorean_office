# Wiki — consignes pour Claude

## On code en TDD

Pour toute évolution du code, dans cet ordre, sans sauter d'étape :

1. écrire le test qui décrit le comportement attendu ;
2. le lancer et **le voir échouer** (pour la bonne raison) ;
3. écrire le code minimal qui le fait passer ;
4. le relancer et le voir passer, puis relancer toute la suite ;
5. nettoyer si besoin, tests toujours verts ;
6. commiter.

Pas de code de production sans test qui l'a demandé d'abord.

## Directives du projet

@directive.md

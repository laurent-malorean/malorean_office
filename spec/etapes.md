# Étapes de développement

Historique et plan des versions successives. Référence fonctionnelle complète : `spec-fonctionnelles.md`.

---

## Étape 1 — Tranche minimale en lecture seule *(terminée)*

**Objectif** : poser l'architecture complète (API sans interface + front web) sur un périmètre réduit, et la tester sur un workspace d'exemple.

**Inclus**
- Plusieurs workspaces, chacun avec sa page principale.
- Pages enfants à toute profondeur.
- Un seul type de bloc : le paragraphe, avec gras et italique.
- Navigation par le fil d'Ariane et par la liste des pages enfants affichée sous la page.
- Barre latérale à gauche, à la manière de Notion : arborescence dépliable des pages du workspace, et sélecteur de workspace tout en bas.
- Tout contenu non encore pris en charge (titre, puce, etc.) s'affiche comme du texte brut, sans erreur.
- Un fichier modifié à la main est visible au rechargement de la page.

**Exclus** : écriture, titres, puces, listes numérotées, cases à cocher, citations, callouts, blocs de code, séparateurs, liens dans le texte, barré, code dans la ligne, recherche, corbeille.

**Décisions prises pendant l'étape**
- Port du serveur : 8090.
- Les pages enfants sont affichées par ordre alphabétique de titre.
- Lancement par un simple serveur web Python, sans Docker.
- À l'ouverture du site, on arrive sur la page principale du premier workspace.
- Dans la barre latérale, le chemin vers la page ouverte est toujours déplié ; les autres dépliages sont mémorisés dans le navigateur.
- Sur petit écran, la barre latérale s'ouvre par un bouton menu.
- Un clic sur un élément du fil d'Ariane ouvre un menu : la page elle-même, puis ses pages enfants (celle qui mène à la page courante est cochée). Un élément sans page enfant s'ouvre directement.

---

## Étape 2 — Titres et table des matières *(terminée)*

**Objectif** : lire confortablement une page longue.

**Inclus**
- Bloc titre, niveaux 1 à 5, avec gras et italique.
- Table des matières à droite, à la manière d'Obsidian : tous les titres de la page, toujours dépliés, en retrait selon leur niveau.
- Un clic sur une entrée fait défiler la page jusqu'au titre ; le titre en cours de lecture est mis en évidence.
- Page d'exemple longue : *Manuel complet*, sous *Guide utilisateur*.

**Décisions prises pendant l'étape**
- Un titre de niveau 6 s'affiche en texte brut.
- La table des matières n'apparaît que si la page contient au moins un titre.
- Elle est fermée par défaut et s'ouvre par un bouton en haut à droite de la page.
- Sur grand écran, une fois ouverte, elle le reste d'une page à l'autre (choix mémorisé dans le navigateur).
- Sur écran étroit, elle s'ouvre par-dessus la page et se referme dès qu'un titre est choisi.

---

## Étapes suivantes *(ordre indicatif, à confirmer)*

1. Les autres types de blocs : puces, listes numérotées, cases à cocher, citations, callouts, blocs de code, séparateurs.
2. Les autres mises en forme : barré, code dans la ligne, liens externes, liens vers une page.
3. La recherche.
4. L'écriture : création de pages, édition des blocs, création de workspace.
5. La suppression et la corbeille.

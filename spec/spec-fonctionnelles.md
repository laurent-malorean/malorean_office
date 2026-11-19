# Spécification fonctionnelle — Modèle, première version

Clone de Notion destiné à la documentation, utilisable à la fois par des humains (interface graphique) et par des IA (API, puis surcouches MCP plus tard).

Cette première version spécifie **le modèle** : ce qui existe, ce que ça contient, comment ça se comporte. Le principe directeur est la simplicité.

---

## 1. Les objets

```
Projet
 └── Workspace (1 ou plusieurs)
      └── Page principale (exactement 1)
           └── Pages enfants (créées depuis une page, à toute profondeur)
```

### 1.1 Projet

- Un projet contient **un ou plusieurs workspaces**.

### 1.2 Workspace

- Un workspace a **une et une seule page principale**.
- Les workspaces sont **indépendants entre eux** : aucune page ne pointe vers une page d'un autre workspace.
- On peut **créer** un workspace. On ne peut **pas en supprimer** dans cette version.
- La page principale **ne peut pas être supprimée**.

### 1.3 Page

- Une page a un **titre**.
- Une page contient une **suite ordonnée de blocs** (voir section 2).
- Une page **ne contient pas d'autres pages**. Elle y renvoie par des **liens**.
- Une page créée depuis une autre page est **rangée sous celle-ci** : elle en devient l'enfant. Ce rangement est fixé à la création.
- Comme dans Notion, une page enfant se crée **depuis un endroit précis de la page d'origine** : le lien vers la nouvelle page apparaît **à cet endroit**. Création et lien sont un seul geste.
- Deux pages rangées sous la même page ne peuvent pas porter **le même nom** : la création est **refusée**. Des titres qui ne diffèrent que par les majuscules, les accents ou la ponctuation comptent comme le même nom.
- Si on supprime le lien qui mène à une page enfant, la page enfant **reste rangée** sous sa page d'origine.
- Une page **ne se déplace pas** dans cette version.

### 1.4 Fil d'Ariane

- Au-dessus de chaque page s'affiche un fil d'Ariane : le chemin de la page principale jusqu'à la page courante, en suivant le rangement.

---

## 2. Le contenu d'une page

### 2.1 Principe

- Le contenu d'une page est **du Markdown**. C'est sa forme de référence.
- Le **bloc** est l'unité de découpage de ce Markdown. Il permet de manipuler le contenu morceau par morceau, par exemple monter ou descendre un bloc dans la page.
- Les blocs se suivent **dans un seul ordre**, comme les éléments d'un fichier Markdown.

### 2.1 bis Modifier une page

- Deux façons de modifier une page **coexistent** :
  - modifier **tout le Markdown** de la page d'un coup ;
  - modifier **bloc par bloc**, comme dans Notion : modifier un bloc, **insérer un bloc entre deux blocs**, supprimer un bloc, le monter ou le descendre.
- L'usage principal attendu : on crée une page, puis on la complète **bloc par bloc**.

### 2.2 Types de blocs

| Bloc | Remarque |
|---|---|
| Paragraphe | |
| Titre | niveaux 1 à 5 |
| Puce | peut contenir des puces ou des listes numérotées |
| Liste numérotée | peut contenir des puces ou des listes numérotées |
| Case à cocher | cochée ou non ; ne contient pas d'autres blocs |
| Citation | |
| Callout | selon le modèle d'Obsidian (voir 2.3) |
| Bloc de code | sans précision de langage |
| Séparateur horizontal | |

**Imbrication** : seules les puces et les listes numérotées peuvent contenir d'autres éléments. Tous les autres blocs sont à plat.

### 2.3 Callout

- Même forme que dans Obsidian : un **type** (note, astuce, avertissement, danger…) qui détermine sa couleur et son icône, et un **titre facultatif**.
- **Non repliable** dans cette version.

### 2.4 Mise en forme dans le texte

À l'intérieur d'un bloc de texte, on peut avoir :

- gras
- italique
- barré
- code dans la ligne
- lien vers une adresse externe
- lien vers une autre page du même workspace

Pas de soulignement.

### 2.5 Lien vers une page

- Un lien vers une page est un **lien ordinaire placé dans le texte** (paragraphe, puce…), pas un type de bloc à part.

---

## 3. Suppression et corbeille

- Chaque workspace a **sa propre corbeille**.
- Une page supprimée va dans la **corbeille**.
- Ses **pages enfants** vont aussi dans la corbeille.
- Tant qu'une page est dans la corbeille, les liens qui pointent vers elle **ne mènent nulle part**.
- Une page peut être **restaurée** depuis la corbeille. Les liens qui pointaient vers elle **fonctionnent de nouveau**.
- Restaurer une page **restaure aussi ses pages enfants**.
- Une page enfant restaurée alors que sa page parente est encore dans la corbeille est **rangée à la racine du workspace**, directement sous la page principale.
- La corbeille **ne se vide pas** : aucune suppression définitive dans cette version.

---

## 4. Recherche

- La recherche fait partie de la première version. Elle ne demande pas de règle particulière.

---

## 5. Hors périmètre de cette version

- Bases de données
- Commentaires
- Soulignement
- Sous-page affichée à l'intérieur d'une page
- Déplacement de page
- Liens entre workspaces
- Suppression d'un workspace
- Suppression définitive (vider la corbeille)
- Callout repliable, bloc repliable
- Langage du bloc de code
- Image, tableau, colonnes, fichier joint, vidéo, intégration, formule, table des matières, couleur, mention

Hors de cette spécification, car techniques : accès et droits, édition simultanée, historique des versions.

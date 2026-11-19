---
title: Manuel complet
---
Ce manuel est volontairement **long**. Il sert à tester l'affichage des titres et la *table des matières* à droite de la page : chaque titre y apparaît, et un clic y mène directement.

Les titres vont du niveau 1 au niveau 5. La table des matières les montre **tous**, dépliés, avec un retrait selon leur niveau.

# Introduction

Le wiki est un outil de **documentation** partagé entre des humains et des intelligences artificielles. Les humains le consultent dans un navigateur ; les IA passent par l'*API*.

Chaque workspace est indépendant. Il possède **une seule page principale**, sous laquelle toutes les autres pages sont rangées.

## À qui s'adresse ce manuel

Ce manuel s'adresse aux **lecteurs** du wiki. Il ne suppose aucune connaissance technique particulière.

Les rédacteurs y trouveront aussi les règles d'écriture des pages, regroupées dans la partie *Écrire une page*.

## Conventions

Les termes en **gras** désignent des notions importantes. Les termes en *italique* désignent des éléments de l'interface.

### Vocabulaire

Un **workspace** est un espace de documentation autonome. Une **page** est l'unité de lecture. Un **bloc** est un morceau de page : un paragraphe, un titre.

### Typographie

Les titres structurent la page. Ils vont du niveau 1, le plus important, au niveau 5, le plus fin.

# Prise en main

Cette partie décrit l'écran du wiki, de gauche à droite.

## La barre latérale

La *barre latérale* occupe la gauche de l'écran. Elle montre l'arborescence complète des pages du workspace courant.

### Déplier et replier

Une petite flèche devant une page indique qu'elle a des **pages enfants**. Un clic sur la flèche les montre ou les cache.

Le chemin jusqu'à la page ouverte est **toujours déplié**, pour qu'on sache où l'on se trouve.

### Changer de workspace

Tout en bas de la barre latérale se trouve le *sélecteur de workspace*. Un clic ouvre la liste de tous les workspaces ; le workspace courant y est coché.

## Le fil d'Ariane

Le *fil d'Ariane* s'affiche en haut de la page. Il montre le chemin depuis la page principale jusqu'à la page courante.

### Aller sur une page parente

Un clic sur un élément du fil d'Ariane ouvre un menu. La première entrée mène à cette page.

### Aller sur une page sœur

Les entrées suivantes du menu sont les **pages enfants** de cet élément. Celle qui mène à la page courante est cochée.

## La table des matières

La *table des matières* s'ouvre à droite de l'écran avec le bouton en haut à droite de la page. Elle est **fermée par défaut**. Elle liste **tous les titres** de la page, dans l'ordre, avec un retrait selon leur niveau.

Une fois ouverte, elle le reste d'une page à l'autre, jusqu'à ce qu'on la referme avec le même bouton.

### Aller à un titre

Un clic sur une entrée fait défiler la page jusqu'au titre correspondant.

### Savoir où l'on est

Pendant la lecture, l'entrée du titre en cours est **mise en évidence**.

#### Sur un petit écran

Quand l'écran est trop étroit, la table des matières s'ouvre par-dessus la page, et se referme dès qu'on a choisi un titre.

# Organisation des pages

Les pages sont rangées les unes sous les autres, à **n'importe quelle profondeur**.

## Page principale

La page principale est la racine du workspace. Elle ne peut **pas être supprimée**.

## Pages enfants

Une page créée depuis une autre page est **rangée sous elle**. Ce rangement est fixé à la création : une page *ne se déplace pas*.

### Ordre d'affichage

Les pages enfants sont affichées par **ordre alphabétique** de titre, dans la barre latérale comme sous la page.

### Profondeur

Il n'y a pas de limite de profondeur. Ce manuel lui-même est rangé sous *Guide utilisateur*, lui-même rangé sous *Accueil*.

#### Exemple de rangement

Accueil, puis Guide utilisateur, puis Manuel complet : c'est le chemin affiché dans le fil d'Ariane de cette page.

##### Remarque sur les titres de niveau 5

Le niveau 5 est le plus fin. Il sert aux remarques et aux précisions de détail.

# Écrire une page

Le contenu d'une page est du **Markdown**. On peut l'écrire dans le wiki, ou directement dans les fichiers avec n'importe quel éditeur.

## Le titre de la page

Un clic sur le titre permet de le modifier sur place : *Entrée* enregistre, *Échap* annule. Le titre ne change pas l'emplacement de la page : les liens vers elle restent valables.

Dans le fichier, le titre est indiqué dans l'en-tête. S'il manque, le **nom du fichier** sert de titre.

## Écrire bloc par bloc

Comme dans Notion, une page est une suite de **blocs**. Un clic sur un bloc l'ouvre en Markdown, sur place.

### Les touches utiles

*Entrée* enregistre le bloc et en ouvre un nouveau juste en dessous. *Maj+Entrée* va à la ligne. *Échap* annule. Vider un bloc le supprime.

Dans une liste, *Entrée* continue la liste ; *Entrée* sur un élément vide en sort. Dans un bloc de code, *Entrée* va à la ligne et *Ctrl+Entrée* enregistre.

### La poignée

Au survol d'un bloc, une poignée apparaît à gauche : **+** ajoute un bloc en dessous, **⋮⋮** ouvre un menu pour modifier, insérer au-dessus, créer une page, monter, descendre ou supprimer le bloc.

### Modifier tout le Markdown

Le crayon en haut à droite ouvre le Markdown de toute la page, pour les modifications d'ensemble.

## Les types de blocs

Paragraphe, titre (niveaux 1 à 5), puce, liste numérotée, case à cocher, citation, callout, bloc de code et séparateur. Les puces et les listes numérotées peuvent contenir d'autres éléments ; un callout peut contenir tous les blocs, y compris d'autres callouts.

Dans le texte : **gras**, *italique*, ~~barré~~, `code`, liens vers une adresse externe et liens vers une autre page.

#### Titres de niveau 6

Le niveau 6 n'existe pas dans le wiki. Un titre de niveau 6 s'affiche comme du texte brut.

## Créer une page enfant

Une page enfant se crée **à un endroit de la page** : son lien apparaît à cet endroit, et elle s'ouvre aussitôt. Trois façons : la poignée d'un bloc, la commande `/page Titre` dans un nouveau bloc, ou *+ Nouvelle page* en bas de la page.

## Quand quelqu'un d'autre a modifié la page

Si la page a changé entre-temps (dans le wiki ou dans un éditeur), l'enregistrement est **refusé** pour ne rien écraser. La page est alors rechargée.

## Supprimer et restaurer

Le bouton corbeille, en haut de la page, envoie la page et ses pages enfants dans la **corbeille**. Les liens vers elle ne mènent plus nulle part, jusqu'à sa restauration. La page principale ne peut pas être supprimée.

# Questions fréquentes

## Pourquoi ma page n'apparaît-elle pas ?

Une page n'apparaît que si sa page parente existe. Un dossier sans fichier du même nom à côté de lui est **ignoré**.

## Pourquoi mon workspace n'apparaît-il pas ?

Un workspace doit contenir **exactement un** fichier Markdown à sa racine : c'est sa page principale. Sans cela, il n'est pas affiché.

## Pourquoi un titre s'affiche-t-il en texte brut ?

C'est probablement un titre de **niveau 6**, qui n'existe pas dans le wiki.

## Pourquoi un lien est-il grisé et barré ?

La page vers laquelle il pointe n'existe pas, ou elle est dans la corbeille.

# Annexe

## Raccourcis

*⌘K* ou *Ctrl K* place le curseur dans la recherche. La touche *Échap* ferme les menus ouverts et annule la modification en cours.

## Historique du manuel

Première version, écrite pour tester la table des matières. Mise à jour avec l'écriture, la recherche et la corbeille.

Fin du manuel.

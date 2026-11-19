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

Dans cette version, le wiki est en **lecture seule**. Les pages sont écrites directement en Markdown, dans des fichiers.

## Le titre de la page

Le titre affiché en haut de la page est indiqué dans l'en-tête du fichier. S'il manque, le **nom du fichier** sert de titre.

## Le contenu

Le contenu est une suite de blocs. Cette version reconnaît deux types de blocs : le **paragraphe** et le **titre**.

### Paragraphes

Un paragraphe est un texte séparé des autres par une ligne vide. On peut y mettre du **gras** et de l'*italique*.

### Titres

Un titre commence par un à cinq dièses, selon son niveau. Un titre peut lui aussi contenir du **gras** ou de l'*italique*.

#### Titres de niveau 6

Le niveau 6 n'existe pas dans le wiki. Un titre de niveau 6 s'affiche comme du texte brut.

### Ce qui n'est pas encore reconnu

Les puces, les listes numérotées, les cases à cocher, les citations, les callouts et les blocs de code ne sont pas encore pris en charge. Ils s'affichent en **texte brut**, sans erreur.

## Voir ses modifications

Après avoir modifié un fichier, il suffit de **recharger la page** dans le navigateur : le wiki relit toujours les fichiers.

# Questions fréquentes

## Pourquoi ma page n'apparaît-elle pas ?

Une page n'apparaît que si sa page parente existe. Un dossier sans fichier du même nom à côté de lui est **ignoré**.

## Pourquoi mon workspace n'apparaît-il pas ?

Un workspace doit contenir **exactement un** fichier Markdown à sa racine : c'est sa page principale. Sans cela, il n'est pas affiché.

## Pourquoi un titre s'affiche-t-il en texte brut ?

C'est probablement un titre de **niveau 6**, qui n'existe pas dans le wiki.

# Annexe

## Raccourcis

La touche *Échap* ferme les menus ouverts : sélecteur de workspace, menu du fil d'Ariane, table des matières sur petit écran.

## Historique du manuel

Première version, écrite pour tester la table des matières.

Fin du manuel.

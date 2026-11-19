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
- La **barre latérale** montre l'arborescence des pages qui ont des sous-pages ; on déplie une page pour voir les siennes. Le chemin de la page affichée est déplié (la page elle-même est marquée, ou, si elle n'a pas de sous-pages, celle qui la contient). Les autres pages s'ouvrent depuis leur page parente ou par la recherche. Ce qui a été déplié n'est pas gardé d'une visite à l'autre.
- Une page créée depuis une autre page est **rangée sous celle-ci** : elle en devient l'enfant. Ce rangement est fixé à la création.
- Comme dans Notion, une page enfant se crée **depuis un endroit précis de la page d'origine** : le lien vers la nouvelle page apparaît **à cet endroit**. Création et lien sont un seul geste.
- Deux pages rangées sous la même page ne peuvent pas porter **le même nom** : la création est **refusée**. Des titres qui ne diffèrent que par les majuscules, les accents ou la ponctuation comptent comme le même nom.
- Si on supprime le lien qui mène à une page enfant, la page enfant **reste rangée** sous sa page d'origine.
- Une page **se déplace** sous une autre page (bouton « Déplacer… » ou IA), comme dans Notion : elle part avec ses **sous-pages** et ses **pièces jointes** ; son bloc quitte l'ancienne page parente et apparaît **à la fin de la nouvelle** ; tous les **liens** du workspace qui la concernent sont corrigés. Refusé pour la page principale, sous elle-même ou une de ses sous-pages, ou si une page porte déjà ce nom à la destination.

### 1.4 Propriétés d'une page

- Une page peut porter des **propriétés** : un **nom** et une **valeur**, par exemple « source » et l'adresse d'où vient le contenu de la page.
- Mêmes règles et même enregistrement que les **propriétés d'Obsidian** : une page ouverte dans Obsidian montre les mêmes propriétés, et inversement.
- Dans cette version, une propriété se crée et se modifie **en texte**, sur une ligne. Une valeur vide est permise.
- Les propriétés d'un autre genre (liste, date, nombre, case à cocher…), écrites par exemple dans Obsidian, **s'affichent telles quelles**, sans pouvoir être modifiées ni supprimées, et sont **toujours conservées**.
- Deux propriétés d'une même page ne portent pas le même nom.
- Le **titre** de la page n'apparaît pas parmi les propriétés : il se modifie comme titre.
- Les propriétés s'affichent dans un bloc **« Propriétés »** sous le titre, repliable. On y **ajoute** une propriété, on **modifie** une valeur en cliquant dessus, on **supprime** une propriété. Une valeur qui est une adresse internet est un **lien**.
- Les IA (ChatGPT, MCP) lisent et écrivent les propriétés. En créant une page à partir de recherches sur internet, elles indiquent la **source**.

### 1.5 Mise à jour en direct

- Une page ouverte dans le navigateur **se met à jour d'elle-même** quand elle est modifiée ailleurs : par une IA (API, MCP), dans Obsidian, à la main ou dans un autre onglet.
- **Pendant une saisie**, elle ne se recharge pas (rien n'est perdu) : un bandeau « Cette page a été modifiée ailleurs » propose de recharger.
- Ses propres enregistrements ne déclenchent pas ce bandeau.
- Un onglet caché ne reçoit rien ; il se met à jour quand on y revient.

### 1.6 Historique d'une page

- Chaque modification d'une page devient une **version** : la date, **qui** l'a faite (la personne connectée, la clé d'API d'une IA, ou « hors du wiki » pour Obsidian ou une modification à la main) et les pages concernées. Des modifications rapprochées (une saisie bloc par bloc) font une seule version.
- Le bouton **« Historique »** d'une page liste ses versions, la plus récente d'abord ; on en **ouvre** une pour la lire, sans la modifier.
- On peut **restaurer** une version : titre, propriétés et contenu reviennent tels qu'ils étaient. C'est une nouvelle version : on ne perd jamais rien. Pour ne pas le faire sans y penser, une fenêtre demande de taper « OUI » : « OK » reste inactif tant que ce n'est pas tapé, « Annuler » ferme sans rien changer.
- L'historique suit une page passée par la corbeille.
- Un workspace suivi par un autre dépôt git n'a pas d'historique propre ; un workspace ignoré par cet autre dépôt (le dépôt du code ignore tous les siens) a le sien.

### 1.7 Fil d'Ariane

- Au-dessus de chaque page s'affiche un fil d'Ariane : le chemin de la page principale jusqu'à la page courante, en suivant le rangement.
- Un clic sur un élément du fil d'Ariane mène **directement** à cette page.

### 1.8 Menu de gauche

- Sur grand écran, le menu de gauche se **replie** (bouton « « » en haut du menu) et se rouvre avec ☰. Le choix est retenu d'une visite à l'autre.
- Sur petit écran, il reste un panneau qui s'ouvre avec ☰.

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
| Callout | selon le modèle d'Obsidian (voir 2.3) ; peut contenir tous les blocs |
| Bloc de code | sans précision de langage |
| Séparateur horizontal | |
| Repère de colonnes | `:::colonnes` (ouvre), `::: colonne Titre` (commence une colonne), `:::` (ferme) ; chacun sur sa ligne, entouré de lignes vides |

**Imbrication** : les puces et les listes numérotées peuvent contenir d'autres éléments ; un callout peut contenir tous les blocs, y compris d'autres callouts. Tous les autres blocs sont à plat.

**Colonnes** : les blocs entre `::: colonne Titre` et le repère suivant forment une colonne ; les colonnes s'affichent côte à côte, chacune sous son titre, et passent les unes sous les autres sur un petit écran. Les repères sont des blocs : on les modifie ou on les supprime comme les autres. Hors du wiki, ils se lisent comme des lignes de texte et les blocs restent à la suite.

### 2.3 Callout

- **Identique à Obsidian** : mêmes types et synonymes, même titre par défaut (le type écrit), mêmes icônes, mêmes couleurs, même forme.
- **Repliable** comme dans Obsidian : déplié ou replié au départ.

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
- Il s'écrit **par rapport au dossier de la page qui le contient**, comme dans Obsidian : depuis la page Livre, sa sous-page Texte s'écrit `livre/texte.md`.
- Quand une IA écrit un lien avec le **chemin complet** de la page (`accueil/livre/texte.md`), le wiki le **corrige** à l'enregistrement et le dit dans sa réponse ; un lien vers une page qui n'existe pas est **signalé**.
- Une IA peut ranger le lien d'une nouvelle sous-page **sous un titre** de la page parente (par exemple « FR »), à la fin de cette section ; refusé si le titre est absent ou en double.
- À la lecture, une IA voit ce qui est à réparer : liens à corriger, liens cassés, sous-pages sans lien (affichées en bas de la page).
- Une IA peut **modifier une seule section** d'une page (sous un titre) ou **ajouter sous un titre**, sans réécrire la page entière.
- Quand une IA réécrit une page ou une section, la réponse dit **ce qui a disparu** (début des blocs) et quelles **sous-pages ne sont plus liées**.
- Une IA peut **renommer** une page, la **mettre à la corbeille** (seulement sur demande) et la **restaurer**.

### 2.6 Importer un PDF depuis son adresse

- En une action (menu « / » : **« /pdf »**, API, ChatGPT, MCP), on donne **l'adresse d'un PDF** et le **titre** de la page à créer.
- La page créée a cette forme : la **source** (l'adresse) dans ses propriétés ; une section **« Raw »** avec le PDF original en pièce jointe ; une section **« Transcript »** avec le texte du PDF en Markdown.
- La page est créée **tout de suite** ; la transcription, longue sur un petit ordinateur, arrive **quelques instants plus tard** (« Transcription en cours… » en attendant ; la page se met à jour d'elle-même).
- Depuis l'interface, la page se crée à l'endroit du « / » ; depuis une IA, sous la page qu'elle indique (la page principale à défaut).
- **Seulement les PDF** : une autre adresse est refusée (la page web viendra ensuite).
- Le titre est obligatoire ; un titre déjà pris par une page voisine est refusé, avant tout téléchargement.
- Une adresse du **réseau local** (la machine, la box, les appareils de la maison) est refusée.
- Mêmes limites que les pièces jointes (taille).
- Un **PDF scanné** (des images sans texte) donne « Aucun texte trouvé » : pas de reconnaissance de caractères dans cette version.

### 2.7 Importer une page web depuis son adresse

- En une action (API, ChatGPT, MCP), on donne **l'adresse** et le **titre** (obligatoire) de la page à créer.
- La page est créée avec sa **source** en propriété ; le **contenu principal** de la page web (sans menus, publicités ni pied de page), converti en Markdown, va sous **« Transcript »**.
- La réponse dit si le contenu a été **récupéré** (oui ou non) et, sinon, **pourquoi** : page construite en JavaScript, connexion requise, site qui refuse les robots, page introuvable, site injoignable. La page est quand même créée.
- Une IA peut alors fournir **son propre transcript**, qui remplace la section « Transcript » : en dernier recours, car une IA ne restitue pas toujours tout le texte.
- La propriété **`transcript`** dit d'où vient le texte : `wiki` (récupéré par le wiki, complet) ou `ia` (fourni par une IA).
- Une adresse de **PDF** est importée comme un PDF (voir 2.6).
- Rien n'est créé si l'adresse est invalide, mène au réseau local, si ce n'est pas une page (image…), ou si le titre est déjà pris.
- Les pages construites en JavaScript ne sont récupérables qu'avec le **navigateur** du wiki, une option à activer sur une machine assez puissante (mesuré : ~450 à 650 Mo de mémoire le temps d'un import). Il ne sert que si la page n'a pas de texte sans lui. Désactivé (par défaut, et sur un Raspberry Pi 3 : essai abandonné après 3 minutes), ces pages sont signalées comme aujourd'hui.
- Le navigateur n'atteint jamais le réseau local : chaque requête de la page (scripts, images, appels, redirections) est vérifiée.

### 2.8 Pièce jointe

- On joint **un fichier de tout type** (PDF, image, tableur…) à une page, depuis le menu « / » ou le « + » : choix « Pièce jointe », puis le fichier.
- Un **bloc** apparaît à cet endroit, avec le nom du fichier. **Cliquer dessus ouvre le fichier** (ou le télécharge, selon son type). Pas d'aperçu dans la page pour l'instant.
- Le bloc est un **lien ordinaire vers le fichier** : dans Obsidian, il s'ouvre de la même façon.
- Le fichier est rangé **avec la page** : il la suit dans la corbeille et à la restauration.
- Un fichier du même nom existe déjà dans la page : le nouveau prend un numéro (« rapport 1.pdf »), comme dans Obsidian.
- **200 Mo** par fichier au plus (réglable).
- Supprimer le bloc **ne supprime pas** le fichier, comme dans Obsidian.
- Les fichiers ne sont accessibles qu'**une fois connecté**, et ils sont ouverts de façon à ne rien pouvoir exécuter dans le wiki.
- Un lien vers un fichier qui n'existe plus **ne mène nulle part**, comme un lien vers une page absente.
- Les IA (ChatGPT, MCP) n'ont pas accès aux pièces jointes dans cette version.

---

### 2.9 Carte mentale

- Un **type de page** du wiki. La commande **« /mindmapping »** demande un nom et crée la carte comme une sous-page, à l'endroit de la commande (son lien y apparaît) ; le fichier porte le nom en kebab-case.
- Une carte a **plusieurs racines**, placées librement ; chaque nœud peut avoir des enfants, à toute profondeur. Les enfants se rangent d'eux-mêmes à droite de leur parent.
- Dans l'arbre d'une racine, les nœuds d'un **même niveau** ont la même largeur (celle du plus large) et forment une **colonne**.
- Un nœud a au moins la **largeur de 10 caractères** (à sa taille de texte).
- Un nœud **trop haut est élargi** jusqu'à être au moins 2,5 fois plus large que haut (sa note passe sur moins de lignes), tant que ça le rend moins haut et sans dépasser 800 px ; les autres nœuds de son niveau (dans l'arbre de sa racine) prennent la même largeur.
- **Écart entre deux colonnes** : 30 % de la plus grande hauteur que parcourt un lien entre elles, entre 48 et 200 px (les liens qui descendent loin ont la place de le faire) ; courbes qui partent et arrivent à l'horizontale.
- **Écart entre deux frères** : 12 px, 20 px si l'un d'eux a une note.
- Une racine a une **bordure 3 fois plus épaisse** que les autres nœuds.
- **Taille selon le niveau** : racine (niveau 1) 20 % plus grande que le niveau 2 ; niveau 3 20 % plus petit que le niveau 2 ; niveau 4 et au-delà 20 % plus petits que le niveau 3.
- Le titre d'un nœud s'affiche **mis en forme** (gras, italique…) et ses **liens** vers des pages du wiki s'ouvrent d'un clic (un lien vers une page absente est marqué comme tel).
- **Double-clic sur le vide** : nouvelle racine à cet endroit. **Double-clic sur un nœud** (ou F2) : modifier son texte.
- **Clic droit sur un nœud** (sur écran tactile : **appui long**) : un menu pour sa **couleur** (celles des canevas Obsidian : rouge, orange, jaune, vert, cyan, violet, ou sans couleur ; elle ne vaut que pour ce nœud), et pour ajouter un enfant, ajouter un frère, modifier, supprimer.
- Pendant la saisie, **Maj+Entrée** ajoute une ligne : les lignes sous le titre forment la **note** du nœud (Markdown : puces, gras, liens…), affichée sous le titre, en plus petit. Entrée valide.
- Nœud choisi : **Tab** ajoute un enfant, **Entrée** un frère, **Suppr** le supprime avec sa branche (confirmation si elle a des nœuds en dessous).
- **Glisser un nœud** au milieu d'un autre : il en devient l'enfant, avec sa branche (pas dans sa propre branche) ; sur son **bord haut ou bas** (le quart du nœud) : il se place **au-dessus ou en dessous** de lui, parmi ses frères ; sur le vide : il devient une racine (avec sa note et sa couleur).
- **Glisser le fond** déplace la vue ; **zoom** : boutons, Ctrl + molette, pincement ; bouton « Tout afficher ».
- **Exporter en image** : bouton qui télécharge la carte entière en PNG (telle qu'affichée, branches repliées comprises), deux fois plus fine que l'écran, au nom de la carte.
- **Replier / déplier une branche** : bouton au bord droit d'un nœud qui a des enfants (« − », ou « +N » : le nombre de nœuds cachés). Préférence d'affichage gardée dans le navigateur : la carte, elle, ne change pas. Ajouter un enfant déplie la branche.
- **Ctrl+Z** (Cmd+Z) annule les derniers changements de la carte, un à un (50 au plus) ; pendant une saisie, il n'annule que le texte. Une carte changée ailleurs ne revient pas en arrière au-delà de ce changement.
- Chaque changement est enregistré aussitôt. Une carte ouverte **se met à jour** quand elle change ailleurs (une IA, un autre onglet, Obsidian), sauf pendant une saisie (à sa fin). Si elle a changé entre-temps, le changement en cours est refait sur la nouvelle version : les deux sont gardés (titre, note, couleur, ajout, suppression ; un déplacement recharge la carte).
- Une carte **n'a pas de sous-pages** (création et déplacement d'une page sous elle refusés).
- Fichier : une liste à puces (l'arbre), la couleur d'un nœud en commentaire au bout de son titre (`<!-- couleur: rouge -->`, invisible dans Obsidian en lecture), la note d'un nœud en citation (`>`) juste sous lui, la place des racines dans l'en-tête (`racines`) et `type: mindmapping`. Lisible dans Obsidian et par les IA, qui savent qu'une page est une carte.

### 2.10 Kanban

- Un **type de page** du wiki, comme Trello. **« /kanban »** demande un nom et crée le tableau sous la page, à l'endroit de la commande, avec trois colonnes : À faire, En cours, Fait. **Chaque carte est une page à elle**, rangée sous le tableau ; on n'y crée pas d'autres sous-pages.
- **Colonnes** : ajouter, renommer (clic sur le titre), supprimer (confirmation si elle a des cartes), réordonner en glissant leur titre.
- **Cartes** : « + Ajouter une carte » en bas d'une colonne (Entrée pour la suivante, Échap pour finir) ; glisser une carte dans sa colonne ou vers une autre ; lâchée sur la colonne hors des cartes (son en-tête, le bas, une colonne vide), elle va en dernier. Une carte fermée montre son titre, sa couleur et des repères : son échéance (voir plus bas), description, avancement de ses checklists (« 1/3 »), nombre de commentaires.
- **Carte ouverte** (une fenêtre) : titre modifiable, couleur (celles des canevas Obsidian), échéance, puis dans l'ordre : la **description** (Markdown, affichée mise en forme), les **tags**, les **checklists** (une ou plusieurs : ajouter, renommer, supprimer ; éléments à cocher, ajouter, supprimer ; avancement en %), les **commentaires** (signés de la personne connectée et datés par le wiki, du plus récent au plus ancien ; on modifie et supprime les siens, jamais ceux des autres, y compris une IA). Supprimer la carte (confirmation).
- **Échéance** (facultative) : un jour choisi dans la fenêtre de la carte (le champ vidé l'ôte). La carte montre la date ; elle devient **« En retard de N jours »** (rouge) à partir du lendemain, **« À faire aujourd'hui »** (orange) le jour même, comme dans le CRM. Les cartes de la **dernière colonne** sont faites : elles gardent leur date, sans retard. Dans la page de la carte : propriété `echeance: '2026-11-10'`.
- **Recherche** : un champ « Rechercher une carte » au-dessus des colonnes ; seules les cartes dont le titre ou la description contient le mot restent visibles (sans compter majuscules ni accents), le nombre de chaque colonne suit. Pendant une recherche, les cartes ne se glissent pas (d'autres sont cachées : la place où la lâcher serait fausse) ; ouvrir une carte, ajouter, renommer fonctionnent.
- **Tags** : des mots courts sur une carte, plusieurs par carte, ajoutés depuis la fenêtre de la carte (champ « Ajouter un tag », Entrée pour le suivant ; il propose ceux du tableau ; « × » pour retirer). La carte fermée les montre ; chacun a une **couleur tirée de son nom** (la même partout). Sous la recherche, **un bouton par tag du tableau** (sans doublon, alphabétique) : cliquer des tags les cumule, et une carte reste visible si elle porte **au moins un** des tags cochés ; ils s'ajoutent à la recherche. Les cartes ne se glissent pas tant qu'un filtre est actif. Ni virgule ni chevron dans un tag. Dans la page de la carte : propriété `tags: Urgent, Site mobile`.
- Chaque changement est enregistré aussitôt, et **n'écrit que la carte touchée** (placer une carte réécrit aussi le rang de ses voisines dont la place change) : deux personnes, ou une personne et une IA, qui changent deux cartes différentes ne se gênent pas. Une carte changée ailleurs entre-temps n'est pas écrasée : le tableau est relu et le geste est à refaire. Sans réponse du serveur (coupure), le changement reste à l'écran et part avec le geste suivant. Un tableau ouvert se met à jour quand il change ailleurs (sauf pendant une saisie, un glisser ou avec une carte ouverte : à la fin).
- **Colonnes** : renommer une colonne garde ses cartes ; supprimer une colonne envoie ses cartes à la corbeille (une page chacune, restaurable). Un seul geste, terminé au lancement suivant s'il est interrompu.
- **Une carte supprimée** va à la corbeille, avec ses pièces jointes ; elle se restaure comme une page.
- **IA (MCP)** : une IA crée un tableau, le lit, ajoute une carte (avec sa description, sa couleur, son échéance, ses tags), la modifie et la déplace dans une colonne, à une place, carte par carte, sans réécrire le tableau. Elle ne supprime ni carte ni colonne.
- Fichiers, lisibles dans Obsidian : la page du tableau donne ses colonnes, dans l'ordre (propriété `colonnes: [À faire, En cours, Fait]` ; sans elle, les trois d'un tableau neuf). Chaque carte est une page sous le tableau (`type: kanban-carte`), nommée d'après son titre à sa création : ses champs en propriétés (`colonne`, `rang`, et seulement si elle les a `couleur`, `echeance`, `tags`), qui se changent dans le tableau et non à la main ; son texte : la description, puis `#### Checklist : nom` et ses cases, puis `#### Commentaires` et `- **auteur** · date · texte` — le même corps qu'une action du CRM.
- **Ancien tableau** : un tableau écrit avant, tout entier dans le texte de sa page (`## colonne`, `### carte <!-- couleur: … -->`…), est rangé en pages, une par carte, à sa première ouverture (un seul geste, terminé au lancement suivant s'il est interrompu) ; rien n'est perdu.

## 3. Suppression et corbeille

- Chaque workspace a **sa propre corbeille**.
- Une page supprimée va dans la **corbeille**.
- Ses **pages enfants** vont aussi dans la corbeille.
- Tant qu'une page est dans la corbeille, les liens qui pointent vers elle **ne mènent nulle part**.
- Une page peut être **restaurée** depuis la corbeille. Les liens qui pointaient vers elle **fonctionnent de nouveau**.
- Restaurer une page **restaure aussi ses pages enfants**.
- Une page enfant restaurée alors que sa page parente est encore dans la corbeille est **rangée à la racine du workspace**, directement sous la page principale.
- Depuis la page Corbeille, une page peut être **supprimée définitivement**, avec ses pages enfants et ses pièces jointes, après **confirmation** dans une fenêtre dédiée.
- Supprimée définitivement, ses **liens disparaissent des autres pages** (et ceux vers ses pages enfants) : un paragraphe ou une puce qui ne contenait que ce lien est retiré ; un lien au milieu d'un texte devient du texte simple. Un lien vers une page qui existe de nouveau à cette place (créée depuis) est gardé.
- On peut **cocher plusieurs pages** (ou toutes, avec la case « Tout sélectionner ») et les supprimer définitivement en une fois.
- La suppression définitive se fait **seulement depuis le wiki** : jamais par une IA (ChatGPT, MCP).
- Le workspace garde dans son historique (git) une copie de ce qui a été supprimé ; elle ne se récupère pas depuis l'interface.

---

## 4. Recherche

- La recherche fait partie de la première version. Elle ne demande pas de règle particulière.

---

## 5. Dictée vocale

- Un **bouton micro** en haut à droite des champs où l'on écrit un paragraphe : description d'une action du CRM, notes d'une fiche, description et commentaires d'une carte Kanban, Markdown d'une page, et le bloc de page qu'on est en train d'écrire. Appuyer sur le micro ne ferme jamais le bloc ni ne l'enregistre : il reste ouvert, comme pendant la frappe.
- Appuyer **commence la dictée** : le bouton devient rouge et dit « Arrêter la dictée » ; appuyer de nouveau l'arrête. Une seule dictée à la fois.
- Le texte apparaît **en direct sous le champ** (en gris, penché : c'est le provisoire), puis entre dans le champ quand il est définitif, **à la position du curseur** ou à la place du texte sélectionné, avec les espaces et la majuscule qu'il faut (majuscule dans un champ vide, après une fin de phrase ou un retour à la ligne).
- Une ligne d'**état sous le champ** dit où en est la dictée : « Démarrage de la dictée… », « Micro ouvert : parlez. », « Je vous entends… ». Si le micro ne s'ouvre pas au bout de 6 secondes, elle dit quoi vérifier (la dictée activée dans les réglages du clavier, le droit d'utiliser le micro). Un message au bas de l'écran serait caché par le clavier d'un téléphone.
- Le navigateur coupe parfois la dictée : elle **repart toute seule**. Un silence, une fois qu'on a parlé, l'arrête sans bruit ; si **rien n'a été entendu**, le message « Aucune voix entendue » dit de parler dès que le bouton est rouge et de vérifier le micro choisi (Safari le signale par « aborted : no speech detected », traité de la même façon).
- Si le navigateur **refuse** (micro refusé, ou wiki ajouté à l'écran d'accueil de l'iPhone ou de l'iPad), un message dit quoi faire (utiliser le micro du clavier) ; il reste écrit sous le champ. Une erreur que le wiki ne connaît pas est écrite avec son code et le texte donné par le navigateur. Un navigateur sans reconnaissance vocale (Firefox sur ordinateur, selon les sources trouvées) n'a pas de bouton.
- Le son est traité par le navigateur (chez Apple ou Google, selon le cas) ; rien n'est envoyé au wiki. Le français est la langue dictée.
- Pas de ponctuation dite (« virgule », « à la ligne ») : le texte est inséré tel que le navigateur le donne.

## 6. Hors périmètre de cette version

- Bases de données
- Commentaires
- Soulignement
- Sous-page affichée à l'intérieur d'une page
- Liens entre workspaces
- Suppression d'un workspace
- Callout repliable, bloc repliable
- Langage du bloc de code
- Image, tableau, colonnes, fichier joint, vidéo, intégration, formule, table des matières, couleur, mention

Hors de cette spécification, car techniques : accès et droits, édition simultanée, historique des versions.

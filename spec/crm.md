# Spécification fonctionnelle — CRM (« /crm »)

Un CRM simple dans le wiki, pour une TPE : **5 personnes au plus** le consultent et le remplissent. On suit des **entreprises**, les **personnes** qui y travaillent et les **actions** échangées avec elles. Tout est enregistré en **Markdown**, lisible dans Obsidian et par les IA, comme le reste du wiki.

Principe directeur : la simplicité. Pas de pipeline de vente, pas de montants, pas de droits par fiche.

---

## 1. Les objets

```
CRM (un ou plusieurs par workspace)
 ├── Projets (dossier)
 │    └── Projet … (un nom, une couleur ; regroupe des actions)
 ├── Entreprises (dossier)
 │    ├── NODATA (toujours présente : les personnes sans entreprise)
 │    └── Entreprise …
 ├── Personnes (dossier)
 │    └── Personne …
 └── Actions (dossier)
      └── Action … (un statut ; avec zéro, une ou plusieurs personnes)
```

### 1.1 CRM

- Un **type de page** du wiki, comme la carte mentale.
- La commande **« /crm »** demande un nom et crée le CRM sous la page, à l'endroit de la commande (son lien y apparaît) ; le fichier porte le nom en kebab-case.
- Un workspace peut avoir **plusieurs CRM** (ex. « Clients », « Partenaires »). Ils sont **indépendants** : chacun a ses entreprises, ses personnes, ses actions et son NODATA.
- Le CRM est la porte d'entrée, en onglets (voir 2.0) : le Kanban des actions, les personnes (et bientôt les entreprises).
- Sous le CRM, **un dossier par sorte de fiche** : Entreprises, Personnes, Actions ; **une page par fiche**. Un dossier naît avec sa première fiche ; ce n'est **pas** une page (aucun fichier ne le représente : le wiki n'en crée plus, et lit encore les anciens). On n'y crée pas d'autres pages.

### 1.2 Entreprise

- Champs : **nom** (obligatoire) ; facultatifs : site web, secteur, adresse, téléphone, **notes** libres (Markdown).
- Dans un CRM, deux entreprises ne portent pas le même nom (mêmes règles que les pages : majuscules, accents et ponctuation ne comptent pas).
- **NODATA** est l'entreprise des personnes qui n'en ont pas. Ce n'est pas une fiche (pas de page) : c'est l'absence d'entreprise. Elle existe donc toujours, ne se renomme pas et ne se supprime pas ; l'onglet Entreprises la montre en premier, avec ses personnes.

### 1.3 Personne

- Champs : **prénom et nom** (obligatoires) ; facultatifs : fonction, e-mail, téléphone, LinkedIn, **notes** libres (Markdown).
- Une personne appartient à **une entreprise à la fois** ; sans entreprise, elle appartient à **NODATA**.
- Elle peut **changer d'entreprise** (« Changer d'entreprise » sur sa fiche) : on choisit la nouvelle entreprise (ou NODATA) et la date du changement. L'ancienne est gardée dans son **parcours** (entreprise, du … au …). Une personne créée depuis la fiche d'une entreprise y entre le jour même.
- Dans un CRM, deux personnes ne portent pas le même nom ; un **e-mail déjà connu** est signalé à la saisie (risque de doublon), sans bloquer.

### 1.4 Action

- Un échange ou une tâche, avec **zéro, une ou plusieurs personnes** (jamais une entreprise seule). Chaque personne est donnée à l'action avec **son entreprise de ce moment** (NODATA si elle n'en a pas) : une action passée reste ainsi attachée à l'ancienne entreprise quand la personne change. On **donne** ou on **retire** une personne depuis la fenêtre de l'action (liste « + Ajouter une personne », « × » pour retirer). Une action sans personne (une tâche, une idée) est dans NODATA ; elle n'apparaît sur la fiche d'aucune personne, seulement dans le Kanban, « Ma semaine » et les projets ; sur sa carte, la zone des personnes reste vide (les cartes gardent la même hauteur). Une personne supprimée du CRM n'est plus montrée sur ses actions.
- Champs :
  - **sens**, facultatif : **IN** (elle vient de la personne vers nous : elle nous contacte, répond, demande un devis…), **OUT** (elle vient de nous vers la personne : appel, envoi d'un livre blanc…), ou **aucun** (le choix par défaut à la création). Dans la fenêtre, un clic sur un sens le choisit, un clic sur le sens choisi le retire. Sans sens, la page n'a pas de propriété `sens`, la carte ne montre ni flèche ni couleur de bord ;
  - **statut** : voir 1.5 ;
  - **date** : au format `2026-10-26`, aujourd'hui par défaut, modifiable. Pour une action en cours, c'est la date à laquelle elle est à faire ; pour une action terminée, celle où elle a été faite ;
  - **titre** : une ligne (ex. « Appel téléphonique pour proposer une démo ») ;
  - **canal** : appel, e-mail, rendez-vous, courrier, salon, réseau social, autre ;
  - **description** : Markdown, facultative ;
  - **auteur** : la personne connectée (ou la clé d'API d'une IA), fixé par le wiki ;
  - **personnes** : voir ci-dessus ; propriété `personnes` de sa page, en liste, `'[[jean-dupont]] · [[acme]]'` (la personne, puis l'entreprise du moment après « · » ; sans « · », NODATA), absente sans personne ;
  - **projet** : **un seul**, ou aucun (« Sans projet ») ; se choisit dans une liste déroulante, voir 1.6 ;
  - **couleur**, facultative : l'une des 10 couleurs des projets (1.6), sans rapport avec celle de son projet. Elle se choisit dans la fenêtre de l'action (une pastille par couleur, et « Sans couleur ») et se voit sur sa carte : toute la carte en prend la teinte (un fond clair de sa couleur, et un bord de sa couleur ; le bord gauche reste celui de son sens). Propriété `couleur` de sa page, absente sans couleur ; une couleur écrite à la main hors de la palette se lit « sans couleur » ;
  - **tags** : des mots courts, **plusieurs** par action, **en plus** de son projet (couleur tirée du nom ; sans doublon, la casse ne compte pas, ni virgule ni chevron). Ils s'ajoutent depuis la fenêtre de l'action (champ « Ajouter un tag », Entrée pour le suivant ; il propose ceux du CRM ; « × » pour retirer) et se voient sur sa carte. Propriété `tags` de sa page, en liste (`tags: [Urgent, Salon]` ; l'ancienne chaîne à virgules est lue aussi), absente sans tag.
- On **modifie** et **supprime** une action (confirmation pour la suppression). Tout le monde peut modifier toutes les actions : l'équipe est petite. Une action n'est **affectée à personne**.

### 1.6 Projet

- Un regroupement d'actions, **propre à un CRM** (ses projets, ses couleurs). Une action a **un seul** projet, ou **aucun** (« Sans projet »).
- Champs : **nom** (obligatoire, unique dans le CRM, mêmes règles que les autres noms) et **couleur**.
- **10 couleurs**, les mêmes pour tous les CRM, **bien distinctes** (rouge, orange, jaune, vert, turquoise, bleu, violet, rose, marron, ardoise). **Plusieurs projets peuvent porter la même couleur**, et un CRM n'a pas de limite de projets. À la création, le wiki donne la couleur **la moins utilisée** du CRM (la première de la liste en cas d'égalité). Un projet qui avait une ancienne couleur (corail, ambre, citron, émeraude, menthe, cyan, ciel, indigo, pourpre, fuchsia) s'affiche avec la plus proche de la nouvelle palette ; son fichier ne change que si on choisit une couleur.
- On **crée**, **renomme**, **change la couleur** et **supprime** un projet (confirmation pour la suppression), dans l'onglet Projets. Renommer un projet ne change rien pour ses actions.
- **Supprimer un projet** : ses actions passent à « Sans projet » (jamais supprimées), puis il va à la corbeille ; le restaurer ne lui rend pas ses actions. Un seul geste, une seule version, terminé au lancement suivant s'il est interrompu (comme pour l'entreprise).

### 1.5 Statut d'une action

Le statut d'une action est la **colonne** où elle est dans le Kanban de son CRM. Trois sont **fixes**, les autres sont les **étapes** du CRM, qu'il choisit :

| Statut | Sens |
|---|---|
| **TODO** | à faire (fixe, toujours la première) |
| **ses étapes** | entre TODO et Done : **Progress** et **WaitingFor** (on attend la personne) tant que le CRM n'a pas choisi les siennes |
| **Done** | fait (fixe) |
| **Cancel** | annulée (fixe) |

- Statut à la création : une action **IN** naît en **TODO** ; pour une action **OUT**, on le choisit parmi ceux du CRM, **Done** par défaut (un appel déjà passé) ; pour une action **sans sens**, on le choisit aussi, **TODO** par défaut (créée depuis une colonne : le statut de la colonne).
- On passe librement d'un statut à **n'importe quel autre** ; un statut qui n'est pas une colonne du CRM est refusé.
- **Cancel** : sans motif obligatoire (la description sert si besoin).
- TODO et les étapes sont les **actions en cours** ; **seules Done et Cancel** sont **terminées**.
- **Étapes d'un CRM** : chaque CRM a sa liste d'étapes, entre TODO et Done (propriété `etapes` de sa page ; elle se change dans le CRM, pas à la main). On peut les **ajouter**, les **renommer**, les **retirer** et les **réordonner**. Une étape **renommée** garde ses actions (et la place qu'elles y avaient) ; une étape **retirée** renvoie ses actions en **TODO** (leur place à la main s'efface). Une étape ne porte ni le nom d'une colonne fixe (TODO, Done, Cancel), ni celui d'une autre étape (la casse ne compte pas), tient sur une ligne et fait 40 caractères au plus. Un nom déjà pris par une autre étape se change en deux fois. Le changement touche plusieurs pages : il est noté, puis terminé au lancement suivant s'il est interrompu. Une action dont le statut a disparu du CRM (page écrite à la main) reste listée, rangée dans la première colonne.

### 2.00 Ma journée

- Un lien **« Ma journée »** à côté de la corbeille ouvre, pour le workspace, les actions **en retard** et **à faire aujourd'hui** de **tous ses CRM**, regroupées par CRM (le titre du CRM est un lien vers lui). Dans chaque CRM, la plus en retard d'abord, puis celles du jour. Chaque ligne dit la date, la personne, le titre et la pastille (rouge « En retard de N jours », ambre « À faire aujourd'hui ») ; un clic ouvre le CRM.
- Sans action en retard ni à faire aujourd'hui : « Rien en retard, rien à faire aujourd'hui. »
- Les actions terminées ou annulées n'y sont jamais.

- **La fenêtre d'une action** est un **panneau à droite**, sur toute la hauteur de l'écran (600 px au plus), qui défile quand il est long ; un clic à côté, ou Échap, le ferme.
  - **Enregistrement à chaque geste**, pour une action **existante** : le statut, la date, le canal, la personne, le projet et le sens dès qu'on les change ; le titre à **Entrée** ou en quittant le champ ; la description en quittant le champ ; les checklists et les commentaires à chaque geste. La fenêtre reste ouverte ; le Kanban et les fiches derrière se mettent à jour. Pas de bouton « Enregistrer » : seulement « Supprimer ». Un titre ou une date vidés reprennent leur valeur. Fermer la fenêtre enregistre ce qui ne l'est pas encore. Changée ailleurs entre-temps : l'écran est relu, la fenêtre se ferme, le geste est à refaire.
  - Une **nouvelle** action garde son bouton **« Enregistrer »** (Entrée dans le titre aussi), qui la crée.
  - Dans le bloc **Personnes**, un lien **« Copier les e-mails »** copie dans le presse-papiers les e-mails des personnes qui en ont, séparés par « , », et le dit (« E-mails copiés. »). Il n'apparaît que si l'une d'elles a un e-mail.
  - **Checklists** : plusieurs, chacune avec son nom, ses éléments à cocher et son avancement en pourcentage, sous la description. Elles se modifient dans le panneau et s'enregistrent **à chaque geste**, comme le reste. Sur la carte de l'action, un repère « 1/2 » (éléments cochés / éléments), sans rien si elle n'a pas d'élément. Dans la page de l'action, elles suivent la description : `#### Liste à cocher : nom` (l'ancien `#### Checklist : nom` est lu aussi) puis une ligne `- [ ]` ou `- [x]` par élément. La description d'une action, pour une IA, ne contient pas ses checklists ; une IA qui modifie une action les garde.
  - **Commentaires** : sous les checklists (pas sur une action en cours de création). Chaque commentaire est **daté** (le jour et l'heure de l'appareil qui l'écrit) et **sans auteur** ; le plus récent d'abord ; on modifie et supprime n'importe lequel. Ils s'enregistrent **à chaque geste** ; un commentaire écrit mais pas encore ajouté l'est à la fermeture de la fenêtre. Sur la carte de l'action, trois repères comme sur une carte de Kanban : « ≡ » (elle a une description), « 1/2 » (checklists), et le nombre de commentaires. Dans la page de l'action ils suivent les checklists (les parties — description, checklists, commentaires — se lisent **dans n'importe quel ordre**, comme sur une carte de Kanban : rien ne se perd) : `#### Commentaires` puis `- AAAA-MM-JJ HH:MM · texte` (les lignes suivantes d'un commentaire en retrait ; l'ancien `- **auteur** · date · texte` est lu aussi, l'auteur ignoré). Les descriptions déjà écrites restent telles quelles, sans devenir des commentaires. Une adresse internet écrite dans un commentaire (seule, entre `<` `>` ou en `[texte](adresse)`) s'affiche comme un lien cliquable, ouvert dans un nouvel onglet.

### 2.01 Historique d'une action

- La fenêtre d'une action **existante** montre, **sous les boutons Supprimer et Enregistrer**, un bloc **« Historique »** : une ligne par changement de **statut** ou de **date**, du plus récent au plus ancien, avec le jour et l'heure, **qui** l'a fait (la personne connectée ou la clé d'une IA) et « Statut : TODO → Progress » ou « Date : 2026-10-20 → 2026-10-27 ». La plus ancienne ligne est la création : « Créée (TODO, 2026-10-20) ».
- Les autres champs (titre, description, canal…) n'y figurent pas. Sans historique enregistré (version jamais prise), le bloc est absent.

### 2.0 Page du CRM : cinq onglets

- **Onglet Kanban** (ouvert d'office) : les actions du CRM, une colonne par statut : TODO, **les étapes du CRM** (Progress et WaitingFor par défaut), Done, Cancel.
  - **Étapes** : les colonnes d'entre TODO et Done se changent **depuis le Kanban**. **« + Ajouter une étape »** (avant Done) ouvre un champ « Nom de l'étape » (Entrée la crée, Échap annule) ; **cliquer le titre** d'une étape la renomme (ses actions la suivent) ; **×** la retire (si elle a des actions, une confirmation dit qu'elles repartent en TODO) ; **glisser son en-tête** la déplace. TODO, Done et Cancel n'ont ni ×, ni renommage, ni glissement. Un nom refusé (colonne fixe, doublon, trop long) s'affiche en message d'erreur. Une action dont le statut n'est plus une colonne est rangée dans TODO.
  - **Glisser une action** d'une colonne à l'autre change son statut ; elle prend **la place où elle est lâchée** (voir « Ordre à la main »).
  - Done et Cancel ne montrent que leurs **10 actions les plus récentes**, la plus récente en haut. S'il y en a davantage, un bouton **« Voir tout (N) »** au pied de la colonne ouvre une **page dédiée** qui les liste toutes (la plus récente d'abord), avec « ← Kanban » pour revenir ; un clic sur une action l'ouvre dans la même fenêtre. Le nombre dans l'en-tête de la colonne reste le total.
  - Dans chaque colonne **en cours**, par date, la plus ancienne d'abord, **sauf l'ordre choisi à la main** ; une colonne terminée (Done, Cancel) reste de la plus récente à la plus ancienne.
  - **Ordre à la main** : lâcher une carte entre deux autres d'une colonne **en cours** (TODO ou une étape) la place là (hors des cartes, tout en bas). L'ordre se garde dans la page de chaque action de la colonne, propriété **`rang`** (1, 2, 3… ; une action sans rang n'a pas de place choisie). Dans une colonne, les actions **classées** passent avant les autres, qui suivent par date (une action nouvelle arrive donc après celles qu'on a rangées). Changer le **statut** d'une action (fenêtre, glisser, IA) **efface** son rang. Pendant un **filtre** (projet, recherche, personne, entreprise), la carte lâchée change de colonne mais **n'est pas placée** : d'autres cartes sont cachées, la place serait fausse.
  - **Largeur des colonnes** : 272 px sur un laptop ; quand l'écran a de la place, les colonnes s'élargissent pour la remplir, jusqu'à **deux fois** cette largeur (544 px), sans jamais dépasser la largeur de l'écran. Trop de colonnes pour tenir : elles restent à 272 px et l'écran défile.
  - **Retard** : une action en cours est **en retard à partir du jour qui suit sa date** ; une action faite (Done) ou annulée (Cancel) ne l'est jamais. Sa carte porte une **pastille rouge « En retard de N jours »** (« de 1 jour » le lendemain) à la place de la date, et un **fond rouge très léger** ; la barre de gauche reste bleue (IN) ou verte (OUT).
  - **À faire aujourd'hui** : une action en cours dont la date est aujourd'hui porte une **pastille orange « À faire aujourd'hui »** et un fond orange très léger.
  - L'en-tête de chaque colonne montre, à côté du nombre de cartes, un **petit chiffre rouge : le nombre d'actions en retard** de la colonne (rien s'il n'y en a pas).
  - Une carte : date, sens (IN ← / OUT →, s'il en a un), titre, ses personnes « Nom (entreprise) » une par ligne (les deux premières, puis « +N »), son projet, ses tags ; un clic ouvre la fenêtre de l'action.
  - **Recherche et filtres** : sur la même rangée que les projets, une **recherche d'action** (le mot est cherché dans le titre et la description, sans compter majuscules ni accents) et deux listes, **« Toutes les personnes »** et **« Toutes les entreprises »** (NODATA comprise ; une action reste visible si **au moins une** de ses personnes, ou de ses entreprises, correspond). Sous la recherche, **un bouton par tag du CRM** (sans doublon, alphabétique) : cliquer des tags les cumule, une action reste visible si elle porte **au moins un** des tags cochés ; la rangée n'apparaît pas sans tag. Tout s'ajoute au filtre par projet : une action n'est montrée que si elle répond à tout. Ils valent aussi pour la page « Voir tout » des statuts terminés ; le total de la bannière ne change pas.
  - **Filtre par projet** : entre le titre et les colonnes, un bouton **« Tous les projets »** à gauche (actif d'office), puis **un bouton arrondi par projet**, à sa couleur. Cliquer des projets les **cumule** (le bouton d'un projet coché est plein, à sa couleur) : le Kanban ne montre que les actions de ces projets, et une action sans projet est masquée ; cliquer de nouveau un projet le décoche ; « Tous les projets » les décoche tous. Sans projet dans le CRM, la rangée n'apparaît pas. Le filtre ne change ni les autres onglets ni le total de la bannière.
  - **Le projet sur la carte** : une étiquette à la couleur du projet, avec son nom ; rien pour une action « Sans projet ».
  - **« + Ajouter une action »** en bas de chaque colonne : la fenêtre d'action s'ouvre au statut de la colonne, avec la **personne à choisir** (chacune avec son entreprise ; facultative : « — Sans personne — ») ; une action IN naît quand même en TODO. Quand **un seul** projet est filtré, la nouvelle action démarre dans ce projet ; sinon, sans projet.
  - **Ajout rapide** : « + Ajouter une action » ouvre, en bas de la colonne, une **ligne** : un champ **Titre de l'action**, la **personne** à choisir dans une liste (chacune avec son entreprise, « Marie Durand · Acme », NODATA si elle n'en a pas ; « — Sans personne — » en tête, choisi d'office à la première ouverture ; ensuite la dernière choisie est proposée) et « Plus de détails ». **Entrée** crée l'action (date du jour, **sans sens**, statut de la colonne, le projet filtré s'il n'y en a qu'un) et la ligne **reste ouverte** pour la suivante ; **Échap** la ferme ; un titre vide ne crée rien ; un titre en cours de saisie est gardé quand l'écran se redessine. « Plus de détails » ouvre la fenêtre complète d'action avec le titre et la personne déjà remplis. Sans aucune personne dans le CRM, le bouton ouvre directement la fenêtre, où l'on peut créer l'action sans personne.
- **Onglet Ma semaine** (à droite de Kanban) : les actions **en cours** (TODO et les étapes) du CRM rangées par jour. **Huit colonnes** : **« En retard »** à gauche (les actions en cours datées d'**avant le lundi affiché**, la plus ancienne d'abord), puis **lundi → dimanche**, les sept toujours visibles même vides, le jour d'aujourd'hui mis en évidence. Les cartes sont **celles du Kanban** (date, sens, titre, personne, projet, pastilles de retard). Un clic ouvre la fenêtre de l'action.
  - **Flèches** « ‹ » et « › » : semaine précédente et suivante ; un bouton **« Aujourd'hui »** revient à la semaine en cours. Le titre dit les dates (« Semaine du 26 oct. au 1 nov. »).
  - **Les filtres du Kanban** (projets, recherche, personne, entreprise) valent aussi pour la semaine.
  - **Glisser une carte** sur un jour change sa **date** (un seul fichier écrit) ; elle est reçue **n'importe où sur la colonne du jour** (en-tête, bas, jour vide) ; on ne dépose pas dans « En retard ».
  - **« + Ajouter une action »** au pied de chaque jour : la date de ce jour est préremplie, le statut est TODO.
- **Onglet Personnes** : une recherche par nom, « Nouvelle personne », et le tableau des personnes : nom (lien vers sa fiche), fonction et entreprise, **nombre d'actions en cours**.
  - Une personne **se déplie** sur la liste de ses actions (en cours d'abord) ; un clic sur une action ouvre **la même fenêtre** que dans le Kanban. Une personne dépliée le reste quand la page se met à jour.
- **Onglet Projets** (à droite d'Entreprises) : chaque projet **se déplie** (▸ / ▾) sur ses **actions en cours**, une par ligne, la plus en retard d'abord, avec les mêmes pastilles que sur la fiche d'une personne ; un clic ouvre la fenêtre de l'action. Un projet déplié le reste quand la page se met à jour. « Nouveau projet » (le nom ; la couleur est la première libre, modifiable), puis la liste : pastille de couleur, nom, nombre d'actions en cours et en retard. Un clic sur les compteurs d'un projet (« Voir les actions de … ») ouvre le Kanban filtré sur lui seul. On y renomme, change la couleur (les couleurs prises sont grisées) et supprime un projet.
- **Onglet Entreprises** : comme Personnes, une recherche (nom, sans compter majuscules ni accents) et « Nouvelle entreprise » à droite ; puis NODATA (masqué pendant une recherche) (les personnes sans entreprise), puis les entreprises : nom (lien vers sa fiche), nombre de personnes, nombre d'actions en cours de ses personnes.
  - **Arbre** : chaque entreprise (et NODATA) se déplie sur ses personnes, chaque personne sur ses **actions en cours**, une par ligne, la plus en retard d'abord (même ligne et mêmes pastilles que sur la fiche d'une personne ; un clic ouvre la fenêtre de l'action). Entreprise et personne, même repliées, montrent en rouge le nombre d'actions **en retard** et en ambre le nombre **à faire aujourd'hui**, quand il y en a. Les niveaux dépliés le restent quand la page se met à jour.
- **Au bout de la ligne des onglets**, à droite : **deux pastilles**, « N actions à faire » (le statut TODO de tout le CRM) et « N actions en cours » (toutes les **étapes** d'entre TODO et Done, WaitingFor comprise ; une action dont le statut a disparu compte « à faire », sa colonne), chacune suivie de « · M en retard » s'il y en a ; une pastille à zéro est grise (« 0 action à faire »), sinon blanche sur fond rouge. Une action en attente (WaitingFor) n'est dans aucune des deux.
- Calculé à l'affichage, jamais écrit dans un fichier ; mis à jour en direct.

### 2.1 Fiche entreprise

- Le détail de l'entreprise (champs modifiables en cliquant dessus, comme les propriétés d'une page).
- La **liste des personnes** de l'entreprise, par ordre alphabétique. Pour chacune, ses **10 dernières actions**, de la plus récente à la plus ancienne, au format :
  `2026-10-26 · OUT · Done · Appel téléphonique pour proposer une démo`
  et un lien « Toutes les actions » vers la fiche de la personne.
- Une section repliée **« Anciennes personnes »** : les personnes passées par l'entreprise, avec leurs actions faites pendant ce temps.
- Bouton « Nouvelle personne » (déjà rattachée à l'entreprise).

### 2.2 Fiche personne

- Le détail de la personne, son entreprise (lien vers sa fiche) et son **parcours**.
- La **liste de toutes ses actions** : d'abord celles **en cours**, puis les terminées (Done et Cancel), chaque groupe de la plus récente à la plus ancienne :
  `2026-10-26 · IN · TODO · Demande de devis pour 3 postes`
- Bouton **« Nouvelle action »**, avec le choix IN / OUT bien visible.
- Bouton « Changer d'entreprise ».

### 2.3 Fiche action

- S'ouvre dans une fenêtre depuis la fiche personne ou la fiche entreprise.
- Montre : sens (IN/OUT), statut, date, titre, canal, description (affichée mise en forme), auteur, entreprise au moment de l'action, et un lien vers la personne.
- Tout est modifiable sauf l'auteur et l'entreprise.

---

## 3. Règles communes avec le reste du wiki

- **Mise à jour en direct** : une fiche ouverte se met à jour quand elle change ailleurs (autre onglet, autre personne, IA, Obsidian), sauf pendant une saisie.
- **Historique** : chaque modification d'une fiche est une version, restaurable.
- **Une intention = une version** : un geste qui modifie plusieurs fichiers les enregistre **tous ensemble, en une seule version** (un seul commit). Interrompu en route (coupure, arrêt du serveur), il est **terminé au lancement suivant** : jamais une moitié de geste enregistrée.

  | Intention | Fichiers modifiés |
  |---|---|
  | Créer, modifier, changer le statut, supprimer une action | l'action (1) |
  | Créer, modifier une personne ; changer d'entreprise | la personne (1) |
  | Créer, modifier une entreprise | l'entreprise (1) |
  | Renommer une entreprise | l'entreprise (1) : les fiches la désignent par le nom de sa page, qui ne change pas |
  | Supprimer une entreprise | l'entreprise (corbeille) + chacune de ses personnes, passées à NODATA (1 + N) ; ses actions gardent l'entreprise du moment de chaque personne |
  | Supprimer une personne | la personne (corbeille) + chacune de ses actions, d'où elle est retirée (1 + N) |
  | Créer un CRM | le CRM + la page où « /crm » a été tapé (2) |

  La première fiche d'un dossier crée aussi le dossier (une page de plus, une fois). Les gestes fréquents (actions, statuts) ne touchent qu'**un seul fichier** : chaque action est une page à elle, et les listes (actions d'une personne, fiches entreprise, Kanban du CRM) sont calculées, jamais recopiées.
- **Recherche** : la recherche du wiki trouve les entreprises, les personnes et le texte des actions.
- **Corbeille** :
  - une action supprimée part à la corbeille, avec ses pièces jointes ; elle se restaure comme une page ;
  - une personne supprimée part à la corbeille et est **retirée de la liste des personnes de chacune de ses actions** ; les actions restent (le geste s'enregistre en une version, comme la suppression d'une entreprise) ; la restaurer ne la remet pas dans ses actions ;
  - une entreprise supprimée (bouton habituel de la corbeille, sur sa fiche) part à la corbeille ; ses personnes passent à **NODATA** (leur parcours garde l'ancienne entreprise, fermée ce jour-là ; leurs actions gardent l'entreprise du moment) ; la confirmation le dit ;
  - restaurer une entreprise ne rattache pas automatiquement les personnes passées à NODATA.
- **IA (API, MCP)** : une IA lit le CRM, crée et modifie entreprises, personnes et actions (ex. : après un rendez-vous, ajouter l'action avec son résumé). Elle ne supprime rien définitivement. La documentation MCP est mise à jour en même temps.
- **Indépendance** : rien n'est partagé entre deux CRM, ni entre deux workspaces.

---

## 4. Enregistrement en Markdown

Les listes affichées (actions d'une personne, personnes d'une entreprise, Kanban du CRM) sont **calculées** à l'affichage, jamais recopiées dans les fichiers : chaque information n'est écrite qu'à un endroit.

Le format est celui de `docs/format-crm.md`, commun avec MALOREAN_NOTES (dossier d'exemple : `tests/fixtures/crm-iso/`). Un dossier par sorte de fiche, une page par fiche, **sans page de dossier** :

```
clients.md                                          type: crm
clients/projets/refonte-du-site.md                  type: crm-projet
clients/entreprises/acme.md                         type: crm-entreprise
clients/personnes/jean-dupont.md                    type: crm-personne
clients/actions/2026-10-26-demande-de-devis.md      type: crm-action
```

Le **titre** du CRM et de chaque fiche est le premier titre `#` de son texte (plus de propriété `title`, lue encore en repli et jamais réécrite) ; le texte de la fiche est ce qui le suit.

**Entreprise** — les champs en propriétés, les notes en texte :

```markdown
---
type: crm-entreprise
site: https://acme.fr
secteur: Industrie
telephone: 01 23 45 67 89
---
# Acme

Notes libres sur l'entreprise.
```

**Personne** — les champs, l'entreprise et le parcours en propriétés, les notes en texte :

```markdown
---
type: crm-personne
fonction: Responsable maintenance
entreprise: '[[acme]]'
parcours: ['[[globex]] · 2024-01-10 → 2026-03-01', '[[acme]] · 2026-03-01 →']
email: jean.dupont@acme.fr
---
# Jean Dupont

Notes libres sur la personne.
```

**Action** — une page à elle : ses champs en propriétés (lisibles et filtrables dans Obsidian), sa description en texte. Elle recevra d'autres éléments au fil des versions (pièces jointes, déjà possibles comme sur toute page ; commentaires…) :

```markdown
---
type: crm-action
personnes: ['[[jean-dupont]] · [[acme]]', '[[marie-durand]]']
sens: IN
statut: TODO
date: '2026-10-26'
canal: e-mail
auteur: laurent
---
# Demande de devis

Pour 3 postes.
```

- Le nom de la page d'une action : sa date et son titre, suivis d'un numéro si le nom est pris (`2026-10-26-demande-de-devis-2`). Changer son titre ne change pas ce nom.
- Les champs d'une action se changent dans le CRM ; dans le bloc « Propriétés » de sa page, ils ne se modifient pas à la main. Une action rendue illisible ailleurs (statut inconnu, dans Obsidian) est laissée de côté par le CRM, jamais effacée.
- Une personne sans entreprise n'a pas de propriété `entreprise` : elle est dans NODATA. L'entreprise et le parcours se changent dans le CRM (« Changer d'entreprise ») ; dans le bloc « Propriétés », ils ne se modifient pas à la main.

---

## 5. Hors périmètre de cette version

- Opportunités, devis, montants, étapes de vente
- Import / export CSV, synchronisation avec une messagerie ou un agenda
- Droits différents selon les fiches
- Fonction dédiée aux données personnelles (RGPD) : le CRM n'est pas sur internet ; une demande d'effacement arrive par e-mail et se traite par la suppression habituelle

## Contexte d'une action dans une liste

Une ligne d'action dit, avant son titre, ce que l'écran ne dit pas déjà : `date · sens · statut · [personne · entreprise] · [projet] · titre`. Le projet s'affiche dans sa couleur, comme sur une carte du Kanban. Une action sans personne ou sans projet n'en dit rien.

| Écran | Personne et entreprise | Projet |
|---|---|---|
| Onglet Projets | oui | non (c'est le projet déplié) |
| Onglets Personnes et Entreprises | non (c'est la personne dépliée) | oui |
| Fiche d'une personne, fiche d'une entreprise | non | oui |
| Liste d'un statut du Kanban | oui | oui |

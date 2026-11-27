# Ontologie du wiki

Le vocabulaire du projet : **ce que chaque mot désigne**, et lui seul. Un mot = une chose, le même dans les spécifications, l'interface, l'API, les outils MCP et le code.

> **Ce document passe avant le code.** Un concept nouveau, renommé ou précisé est écrit ici **avant** le premier test et la première ligne de code (voir `CLAUDE.md`). Le code reprend les mots d'ici ; s'il faut un autre mot, on change d'abord ce document.

Les noms de la colonne « Dans le code » sont ceux des classes et des types ; les mots du métier restent en français partout où la personne les voit.

---

## 1. Rangement

| Concept | Définition | Dans le code |
|---|---|---|
| **Projet** | Ce qui réunit un ou plusieurs workspaces. | — |
| **Workspace** | Un wiki complet, **indépendant** des autres : ni pages, ni mémoire, ni limites, ni fichiers partagés. A une seule page principale. Se crée, ne se supprime pas. | `Workspace` |
| **Page** | L'unité du wiki : un titre, une suite de blocs, des propriétés. Un fichier Markdown. Ne contient pas d'autres pages : elle y renvoie par des liens. | `Page` |
| **Page principale** | La page racine d'un workspace. Une seule ; ne se supprime pas. | — |
| **Dernier workspace ouvert** | Le workspace où l'on était en dernier, sur cet appareil : le wiki ouvert sans workspace dans son adresse y revient (sur sa page principale). S'il n'existe plus, ou la première fois, c'est le premier workspace par ordre alphabétique. | `openingWorkspace` |
| **Identifiant de page** | La position d'une page dans le rangement, de la page principale à elle-même (`accueil/livre/texte`). Ce n'est **pas** un lien Markdown. | `PageId` |
| **Sous-page** (page enfant) | Page rangée sous une autre. Deux sous-pages d'une même page ne portent pas le même nom. | `PageSummary`, enfants |
| **Branche** | Une page de l'arborescence de la barre latérale avec ses sous-pages directes ; sert à déplier un niveau à la fois. | `Branch` |
| **Lien** | Renvoi d'une page vers une autre page du même workspace, vers une pièce jointe ou vers une adresse internet. | `PageLink`, `FileLink`, `ExternalLink` |
| **Déplacement** | Ranger une page (avec ses sous-pages et pièces jointes) sous une autre ; les liens du workspace suivent. | `Moves` |

## 2. Contenu d'une page

| Concept | Définition | Dans le code |
|---|---|---|
| **Bloc** | Un élément de premier niveau du contenu : paragraphe, titre, puce, liste numérotée, case à cocher, citation, callout, code, séparateur, tableau. Garde son Markdown d'origine. | `Block` (`Paragraph`, `Heading`, …) |
| **Tableau (de texte)** | Un bloc fait de lignes de cellules séparées par des barres verticales, avec une ligne d'en-tête suivie d'une ligne de tirets, comme en Markdown (Obsidian l'affiche de même). Affiché en vrai tableau : en-tête, lignes, alignement des colonnes (`:---`, `:---:`, `---:`), mise en forme et liens dans les cellules. Le Markdown reste le fichier : modifier le bloc, c'est modifier ce texte. | `Table` |
| **Retour à la ligne** | Un simple retour à la ligne dans un paragraphe, une puce ou une citation : affiché tel quel, comme dans Obsidian (pas fondu en une espace). Une ligne vide sépare deux blocs. | — |
| **Colonnes** | Des blocs mis côte à côte, chacun sous le titre de sa colonne, entre un repère d'ouverture et un repère de fin. Sur un petit écran, les colonnes passent les unes sous les autres. Dans un autre outil Markdown, on lit les mêmes blocs à la suite. | `groupColumns` |
| **Repère de colonne** | Une ligne seule, propre au wiki, qui ouvre les colonnes (`:::colonnes`), commence une colonne (`::: colonne Titre`) ou ferme les colonnes (`:::`). C'est un bloc, qu'on modifie ou supprime comme les autres. | `ColumnMarker` |
| **Planning mensuel** | Une page « AAAA-MM. Task », créée sous la page courante par la commande « /task_monthly » après le choix du mois (par défaut le mois à venir) : « Month » (Début mois, Fin mois, Sans récurrence), « Week » avec une sous-section par semaine qui touche le mois (lundi à vendredi, même à cheval sur deux mois), « Days » et « Tasks » avec cinq cases vides ; aucune tâche par défaut. Un mois qui a déjà son planning n'est pas écrasé. | `monthly_plan`, `CreateMonthlyPlan`, `InvalidMonth` |
| **Propriété** | Un couple nom / valeur dans l'en-tête de la page, comme Obsidian. Le titre n'en est pas une. | `Property` |
| **Type de page** | Ce qui fait d'une page autre chose qu'une page ordinaire : sa propriété `type`. Une page d'un type n'a pas de sous-pages ; tout son contenu est dans son fichier, dans un format à lui. | `PageType` |
| **Adresse collée** | Une adresse internet (http ou https) collée seule dans un bloc en saisie : elle devient un lien cliquable, `<adresse>` ; collée sur un texte sélectionné, ce texte devient le lien, `[texte](adresse)`. Gardée telle quelle dans un bloc de code, dans du code entre accents graves, ou là où un lien s'écrit déjà (après `](` ou `<`). | `pastedLink` |
| **Pièce jointe** | Un fichier déposé sur une page, rangé avec elle. | `Attachments` |
| **Bloc pièce jointe** | Un bloc qui n'est qu'un lien vers une pièce jointe : une bande sur toute la largeur de la page, avec le nom du fichier ; un clic ouvre le fichier. | `isAttachment` |
| **Image** | Une pièce jointe PNG, JPEG, GIF, WebP ou SVG. Son bloc l'affiche dans la page au lieu de la bande ; un clic la montre en grand. Enregistrée en `![nom](fichier)`, qu'Obsidian affiche aussi ; un ancien bloc `[nom](fichier)` vers une image s'affiche de même. | `is_image`, `isImage` |
| **Barre de la page** | La ligne en haut de l'écran : le fil d'Ariane et les boutons de la page (hors connexion, déplacer, historique, corbeille, télécharger, modifier, table des matières). | `topbar` (interface) |
| **Fil d'Ariane** | Le chemin de la page, de la page principale à elle ; un toucher sur un élément mène à sa page. | `renderBreadcrumb` (interface) |
| **Affichage téléphone** | Sur un écran étroit (téléphone), la barre de la page tient sur une ligne : le menu, un retour à la page parente (‹), le titre de la page (un toucher montre le fil d'Ariane complet), « Modifier » et « ⋯ ». « ⋯ » ouvre les **autres actions de la page**, chacune avec son nom, dont « Ajouter une propriété ». La barre se cache quand on descend dans la page et revient quand on remonte ; titres et marges sont plus petits. Une page sans propriété ne montre pas « + Ajouter une propriété ». | `headerVisibility`, `more-button` (interface) |
| **Dépôt de fichiers** | Des fichiers glissés depuis l'ordinateur et lâchés sur la page, ou collés (⌘V) : chacun devient une pièce jointe, à l'endroit où on les lâche (une ligne le montre), après le bloc en cours de saisie s'ils sont collés, sinon à la fin de la page. | `uploadFiles` |
| **Transcription** | Le texte d'un PDF, ou d'une page web, écrit dans une page à l'import. | `Transcriber` |

## 3. Types de page

### Carte mentale
| Concept | Définition |
|---|---|
| **Carte mentale** | Type de page. Des racines placées librement sur une surface, chacune portant un arbre de nœuds. |
| **Racine** | Un nœud de départ, avec sa place sur la surface (seule chose gardée en position). |
| **Nœud** | Un titre d'une ligne, des enfants, une note et une couleur facultatives. Se désigne par son chemin. |
| **Titre d'une carte mentale** | La ligne « # Titre » du corps, comme dans Malorean Notes (le format du fichier est le même dans les deux applications, la valeur du type est « mindmapping »). Une carte nouvelle s'écrit avec cette ligne et sans « title: ». Renommer une carte change cette ligne, et « title: » seulement s'il existe déjà, pour qu'il ne la contredise pas ; le reste du fichier ne change pas. À la lecture, « title: » l'emporte s'il existe (cartes écrites avant, au titre dans l'en-tête seul) ; sans aucun des deux, c'est le nom du fichier. Le même titre partout : liste, arbre, recherche, corbeille, carte ouverte, renommage par l'API ou le MCP. |
| **Couleur d'un nœud** | Facultative : l'une des 10 couleurs de la palette des projets du CRM (rouge, orange, jaune, vert, turquoise, bleu, violet, rose, marron, ardoise), mêmes noms et mêmes valeurs hexadécimales que dans Malorean Notes, une seule valeur pour les deux thèmes. Bordure : la couleur ; fond : 18 % de la couleur sur le fond de la carte ; halo du nœud choisi : 2 points de la couleur à 35 %. Un nom écrit en majuscules ou avec des espaces autour se lit de même. L'ancienne couleur « cyan » s'affiche comme turquoise. Un nom inconnu se lit « sans couleur » mais **reste dans le fichier** tant qu'on n'en choisit pas une autre. |
| **Fichier iso** | Le fichier d'une carte mentale est le même dans Malorean Office et dans Malorean Notes : copié de l'un à l'autre, il s'ouvre à l'identique, sans perte. |
| **Ligne hors format** | Une ligne du fichier d'une carte que l'application ne comprend pas : paragraphe, titre « # » ou « ## », tableau, bloc de code, ligne en retrait ni puce ni citation, ligne vide, propriété d'en-tête inconnue. Elle n'est pas montrée sur la carte et n'est **jamais perdue** : à l'enregistrement elle reste à sa place, identique octet pour octet. Seul ce que le geste change est réécrit ; un geste sans effet rend le fichier tel quel. |

Code : `MindMap`, `Root`, `Node` ; `mindmap_heading` (lire la ligne « # Titre »), `with_mindmap_heading` (l'écrire).

### Kanban (d'un CRM)
| Concept | Définition | Dans le code |
|---|---|---|
| **Kanban** | L'onglet d'un CRM qui montre ses actions en colonnes, une par statut (TODO, ses étapes, Done, Cancel). Ce n'est **pas** un type de page : le type de page « Kanban » d'avant est retiré, le CRM le remplace. | — |
| **Ancienne page Kanban** | Une page d'un tableau Kanban d'avant (ou d'une de ses cartes) : elle s'ouvre comme une page ordinaire, son texte et ses propriétés tels quels, ses cartes en sous-pages ; rien n'est perdu. | — |
| **Carte** | Une action, telle qu'elle se montre dans une colonne du Kanban d'un CRM. | — |
| **Colonne** | Un statut du CRM, dans le Kanban. Les étapes changent en donnant la liste voulue, chacune avec le nom qu'elle portait. Une colonne terminée (Done, Cancel) montre ses 10 plus récentes ; « Afficher 10 de plus (N restantes) » en montre davantage. | `ColumnChange`, `ColumnPlan` |
| **Corps d'une action** | Ce qu'une action écrit dans le texte de sa page : la description, puis les checklists, puis les commentaires ; et ses tags et son rang en propriétés. Un corps invalide (commentaire vide, checklist sans nom) est refusé. | `card_body`, `split_card_body`, `InvalidCard` |
| **Tag** | Un mot court sur une action du CRM, plusieurs par action ; sa couleur est tirée de son nom (la même partout). Se crée en l'ajoutant ; filtre le Kanban et « Ma semaine » d'un CRM. Écrit en liste dans la page (`tags: [a, b]`). Le CRM, une entreprise, une personne et un projet en portent aussi (`ChangeTags`) ; un bouton par tag filtre les onglets Personnes, Entreprises et Projets, comme le Kanban filtre les actions. | `Action.tags`, `ChangeTags` |
| **Checklist** | Des éléments à cocher, sur une action du CRM : un nom et des éléments, chacun coché ou non. Une action peut en avoir plusieurs. Écrite `#### Liste à cocher : nom` dans la page (l'ancien `#### Checklist : nom` est lu aussi). | `Checklist` |
| **Commentaire** | Un texte **daté**, **sans auteur**, ajouté à une action du CRM : le plus récent d'abord ; on modifie et supprime n'importe lequel (une seule personne écrit, comme dans MALOREAN_NOTES). Écrit `- AAAA-MM-JJ HH:MM · texte` dans la page de l'action. | `Comment` |
| **Lien dans un commentaire** | Une adresse internet (http ou https) écrite dans un commentaire, seule, entre `<` `>` ou en `[texte](adresse)` : elle s'affiche comme un lien cliquable, qui s'ouvre dans un nouvel onglet ; le reste du commentaire s'affiche tel qu'écrit. | `commentParts` (interface) |

**Pourquoi le type de page Kanban a été retiré** : le Kanban d'un CRM faisait déjà tout ce que faisait un tableau Kanban (colonnes, cartes rangées à la main, couleur, tags, checklists, commentaires, ajout rapide, action sans personne ni sens). Deux modules presque identiques, c'étaient deux façons de faire la même chose, deux codes à tenir à jour et deux comportements qui finissaient par diverger. On garde le seul CRM : un tableau de tâches est un CRM dont les actions n'ont ni personne ni sens. Rien n'est converti : une ancienne page Kanban reste lisible comme une page ordinaire.

Code : `order_pages` range les actions d'une colonne. `checked_page` vérifie qu'une page est du type attendu (CRM, fiche, projet) ; `card_entries` lit les actions d'un CRM, en laissant de côté celles rendues illisibles ou supprimées pendant la lecture.


### CRM
| Concept | Définition |
|---|---|
| **CRM** | Type de page. Le suivi des entreprises, des personnes et des actions échangées avec elles. Un workspace peut en avoir plusieurs, indépendants. |
| **Fiche** | Une page d'un CRM : entreprise, personne, action ou projet. Une page par fiche, rangée dans le dossier de sa sorte. Son **titre** est le premier titre `#` de son texte (pas une propriété) ; le **texte** est ce qui suit. |
| **Dossier** (de fiches) | Le dossier d'un CRM qui range les fiches d'une sorte : entreprises, personnes, actions, projets. Ce n'est **pas** une page : aucun fichier ne le représente, il naît avec sa première fiche. Les anciens dossiers-pages (`crm-dossier`) restent lus, jamais recréés. | `FOLDER_TYPE` (ancien) |
| **Format commun** | Le contrat de fichiers d'un CRM, partagé avec MALOREAN_NOTES : un dossier de CRM copié de l'un à l'autre marche sans conversion. Décrit dans `docs/format-crm.md`, avec un dossier d'exemple commun (`tests/fixtures/crm-iso/`) et un test de conformité. La référence est le format de MALOREAN_NOTES. | — |
| **Entreprise** | Une organisation. Son nom est unique dans le CRM. |
| **NODATA** | L'absence d'entreprise. Ce n'est **pas** une fiche : toujours présente, ni renommée ni supprimée. |
| **Personne** | Quelqu'un, rattaché à **une** entreprise à la fois (NODATA sinon). Son nom est unique dans le CRM. Supprimée, elle va à la corbeille et est retirée de ses actions, qui restent (la restaurer ne la remet pas dans ses actions). | `DeletePerson` |
| **Parcours** | Les entreprises par lesquelles une personne est passée, avec leurs dates. |
| **Passage** | Un élément du parcours : une entreprise, du … au … (fin vide : elle y est encore). |
| **Action** | Un échange ou une tâche : ce qu'on a à faire, ou qu'on a fait, avec **zéro, une ou plusieurs personnes** (on en donne et on en retire après coup, `AssignPersons`) : statut, date, titre, canal, description, couleur (facultative), tags, checklists, commentaires. L'entreprise de chaque personne est celle du moment où elle a été donnée. |
| **Personnes d'une action** | Les personnes de l'action, sans doublon, chacune avec **son entreprise du moment**. Une action sans personne est dans NODATA. Écrites `personnes: ['[[jean-dupont]] · [[acme]]', '[[marie-durand]]']` ; sans « · », la personne était dans NODATA. Une personne supprimée du CRM n'est plus montrée. | `Action.persons`, `ActionPerson`, `ActionPersonLine` |
| **Entreprise du moment** | L'entreprise qu'avait une personne quand elle a été donnée à l'action (NODATA sinon) : elle ne change pas quand la personne change d'entreprise, ni quand l'entreprise est supprimée. | `ActionPerson.company` |
| **Note liée** | Une note (page ordinaire) du workspace à laquelle une action renvoie, par son titre. Se lie et se délie depuis la fenêtre de l'action (recherche de notes) ; la carte en dit le nombre ; une note liée sans page reste liée. Écrite `notes: ['[[titre]]']`. | `Action.notes`, `ActionNoteLine` |
| **Étape** (d'un CRM) | Une colonne du Kanban du CRM entre TODO et Done ; chaque CRM a les siennes (Progress et WaitingFor tant qu'il n'a pas choisi). TODO, Done et Cancel sont fixes ; seules Done et Cancel terminent une action. Une étape renommée garde ses actions ; une étape retirée renvoie les siennes en TODO. | `check_steps`, `statuses_of`, `ColumnChange`, `ChangeSteps`, `InvalidSteps` |
| **Rang** (d'une action) | Sa place choisie à la main dans la colonne de son statut du Kanban. Les actions classées passent avant les autres (rangées par date) ; changer de statut l'efface. | `Action.rank`, `OrderActions` |
| **Statut** | TODO, Progress, WaitingFor, Done, Cancel. On passe librement de l'un à l'autre. |
| **Date** (d'une action) | Pour une action en cours, la date où elle est à faire (la date butoir) ; pour une action terminée, le jour où elle a été faite. | `Action.date` |
| **En retard** | Une action **en cours** dont la date est passée, à partir du jour qui suit sa date. Une action terminée (Done) ou annulée (Cancel) n'est jamais en retard. | `isLate` (interface), `late_days` (domaine, pour les IA) |
| **Arbre des entreprises** | L'onglet Entreprises : trois niveaux qui se déplient, l'**entreprise**, ses **personnes**, puis les **actions en cours** de chaque personne (une par ligne, la plus en retard d'abord). Chaque niveau replié dit combien d'actions sont en retard et à faire aujourd'hui. | `companiesPanel` (interface) |
| **Ma journée** | Une vue du workspace : les actions **en retard** et **à faire aujourd'hui** de **tous les CRM** du workspace, regroupées par CRM, la plus en retard d'abord. | `OpenDay` (application), `renderDay` (interface) |
| **Ma semaine** | Un onglet **d'un CRM** : les actions **en cours** de ce CRM rangées par jour, du **lundi au dimanche**, plus une colonne **« En retard »** pour celles d'avant la semaine affichée. Un seul CRM : les CRM sont isolés. | `weekColumns` (interface) |
| **À faire aujourd'hui** | Une action en cours dont la date est aujourd'hui : pas encore en retard, mais c'est le dernier jour. | `isDueToday` (interface), `is_due_today` (domaine, pour les IA) |
| **Projet** (d'un CRM) | Un regroupement d'actions, propre à un CRM : une action a **un seul** projet, ou aucun. Un nom (unique dans le CRM) et une couleur. Une page du dossier des projets. **Pas** le « Projet » de la section 1, qui réunit des workspaces. | `crm-projet` |
| **Contexte d'une action** | Dans une liste d'actions du CRM, ce que l'écran ne dit pas déjà, avant le titre de l'action : sa **personne et son entreprise** (onglet Projets, liste d'un statut du Kanban), son **projet** dans sa couleur (onglets Personnes et Entreprises, fiches d'une personne et d'une entreprise, liste d'un statut du Kanban). Une action sans personne ou sans projet n'en dit rien. | `actionLead`, `actionItems` (interface) |
| **Couleur d'un projet** | L'une des 10 couleurs de la palette, bien distinctes les unes des autres. **Plusieurs projets d'un CRM peuvent avoir la même.** Les anciennes couleurs, retirées de la palette, s'affichent comme la couleur la plus proche. | `PROJECT_COLORS` |
| **Couleur d'une action** | Facultative : l'une des couleurs des projets, choisie dans la fenêtre de l'action, visible sur sa carte. Sans rapport avec la couleur de son projet. | `Action.color` |
| **Sans projet** | L'absence de projet d'une action. Ce n'est pas une fiche, comme NODATA pour l'entreprise. | — |
| **En cours** / **terminée** | En cours : TODO, Progress, WaitingFor. Terminée : Done, Cancel. |

Code : `Action`, `Career`, `Stint`, et les fonctions `is_open`, `change_company` du domaine.

## 4. Vie d'une page

| Concept | Définition | Dans le code |
|---|---|---|
| **Version** (d'une page) | L'empreinte de l'état enregistré. Toute écriture porte la version lue ; si elle a changé, l'écriture est refusée. | `Page.version` |
| **Conflit de version** | Le refus d'une écriture faite sur un état périmé. Rien de ce qui a été saisi n'est perdu. | `VersionConflict` |
| **Historique** | La suite des enregistrements d'un workspace, avec date, auteur et raison. | `History` |
| **Version enregistrée** | Un enregistrement de l'historique, restaurable. | `Version` |
| **Confirmation par saisie** | La fenêtre qui protège d'un clic fait sans y penser (restaurer une version enregistrée) : la personne tape « OUI » ; « OK » reste inactif tant que ce n'est pas tapé ; « Annuler » ferme sans rien faire. | `confirmDialog`, `typedWord` |
| **Corbeille** | Là où va une page supprimée, avec ses sous-pages ; on la restaure, sous sa page d'origine si elle existe. Tant qu'elle y est, les liens vers elle restent (barrés) ; supprimée définitivement, ses liens sont retirés des autres pages. Une IA ne supprime jamais définitivement. | `Trash` |
| **Mise à jour en direct** | Une page ouverte se met à jour quand elle change ailleurs, sauf pendant une saisie. | `ChangeHub`, `PageChanges` |
| **Intention** (geste) | Une action de la personne ou de l'IA qui peut toucher plusieurs fichiers. **Une intention = une version** : tout est enregistré ensemble, ou terminé au lancement suivant. | `Intents` |
| **Cas d'usage** | Le code d'une intention : une classe, un verbe. | `application/` |

## 5. Saisie à la voix

| Concept | Définition | Dans le code |
|---|---|---|
| **Dictée** | Saisir un texte à la voix dans un champ de texte : le texte s'insère à la position du curseur, comme une frappe. Une seule à la fois. | `dictatable` (interface) |
| **Moteur de dictée** | Ce qui transforme la voix en texte. Interchangeable : la reconnaissance du navigateur aujourd'hui ; plus tard, peut-être, Whisper sur le serveur. | `dictation-engines.js` (interface) |
| **Texte provisoire** | Le texte que le moteur propose pendant qu'on parle ; il est remplacé par le texte définitif et n'est jamais enregistré. | — |
| **Texte définitif** | Ce que le moteur a fini de reconnaître : c'est lui qui s'insère dans le champ. | — |

## 6. Qui agit

| Concept | Définition | Dans le code |
|---|---|---|
| **Compte** | Une personne qui se connecte au wiki ; voit tous les workspaces. | `Accounts` |
| **Session** | La connexion d'un compte ; révocable. | `RevokedSessions` |
| **Clé d'API** | L'accès d'une IA, limité à ses workspaces. Son nom signe ses écritures (« clé chatgpt »). | `ApiKey` |
| **Auteur** | Le compte ou la clé qui a fait un enregistrement. | — |
| **Serveur MCP** | La porte des IA : les mêmes intentions que l'interface, par la clé d'API. Pas une deuxième application. | `api/mcp.py` |

## 7. Vocabulaire du code

| Mot | Sens |
|---|---|
| **Domaine** | Les règles du wiki, sans fichier ni réseau ni horloge. |
| **Application** | Les cas d'usage : une intention par classe. |
| **Port** | Ce dont un cas d'usage a besoin du dehors (stockage, historique, accès réseau), décrit sans dire comment. |
| **Adaptateur** | Ce qui parle au dehors : l'API, le MCP (vers les clients) ; le stockage Markdown, git, le réseau (vers les ports). |
| **Horloge** | Le jour et l'heure du wiki, reçus par un cas d'usage (port `Clock`) ; jamais lus ailleurs. Un test la fixe. |
| **Dépôt** (repository) | Le stockage d'un workspace, vu par les cas d'usage par ses ports. |

---

## 8. Mots à ne pas confondre

- **Version** : l'empreinte d'une page (conflits) **≠** un enregistrement de l'historique. Dans le texte, dire « version de la page » pour l'une, « version enregistrée » pour l'autre.
- **Branche** : un niveau de l'arborescence **≠** une branche git. Le wiki n'utilise pas les branches git.
- **Action** : une action du CRM (un échange ou une tâche) **≠** un geste de la personne ou de l'IA, qui s'appelle **intention**.
- **Projet** : un projet **du CRM** (regroupe des actions, a une couleur) **≠** le « Projet » de la section 1 (réunit des workspaces, presque inutilisé). Dire « projet du CRM » quand le doute est possible.
- **Tag = étiquette** : le wiki dit « tag » (interface, API, MCP) ; MALOREAN_NOTES dit « étiquette » ; c'est la même chose, écrite `tags` dans le fichier. De même, la « checklist » du wiki est la « liste à cocher » du format commun.
- **Tag ≠ projet** : un tag est un mot sur une action du CRM (plusieurs par action, créé en l'ajoutant) ; un projet est un regroupement d'actions du CRM (un seul par action, avec une couleur, créé dans l'onglet Projets). Une action peut avoir un projet et des tags.
- **Étape ≠ passage** : une **étape** est une colonne du Kanban d'un CRM ; un **passage** est un séjour d'une personne dans une entreprise (son parcours).
- **Carte** : une carte du Kanban d'un CRM (une action) **≠** une carte mentale. Dire « carte mentale » en entier ; « carte » seule = une action dans le Kanban.
- **Tableau** : un tableau de texte (bloc de cellules d'une page) **≠** un tableau d'un CRM (colonnes de cartes, liste de personnes). Dire « tableau de texte » quand le doute est possible.
- **Séparateur** : le trait horizontal d'un bloc `---` **≠** un repère de colonne (`:::`). Dire « séparateur » pour le trait, « repère de colonne » pour les colonnes.
- **Fiche** : une page d'un CRM **≠** une page ordinaire.
- **Entreprise / NODATA** : NODATA n'est pas une entreprise, c'est l'absence d'entreprise.
- **Dictée** : saisie à la voix dans un champ **≠** transcription (le texte d'un PDF ou d'une page web importés). Dire « dictée » pour la voix, « transcription » pour un import.
- **Clé** : la clé d'API d'une IA **≠** la clé secrète de signature des sessions.
- **En cours** : « actions en cours » désigne TODO, les étapes du CRM (Progress, WaitingFor…) ; les terminées sont Done et Cancel.
- **Ma journée ≠ Ma semaine** : « Ma journée » est une vue du workspace (tous ses CRM, en retard et du jour) ; « Ma semaine » est un onglet d'un seul CRM (les sept jours).

### Mots refusés dans l'interface

Un test lit ce tableau : aucun de ces mots ne doit apparaître dans l'interface (`web/`), car l'ontologie en a choisi un autre.

| Mot refusé | Mot du wiki |
|---|---|
| Contact | Personne |
| Société | Entreprise |
| Opportunité | Action |
| Tâche | Action |

## 9. Tenir ce document à jour

1. Avant de coder un concept nouveau : l'ajouter ici (définition, nom dans le code).
2. Avant de renommer : changer ici d'abord, puis le code, les specs, l'interface et `docs/mcp.md` ensemble.
3. Deux mots pour la même chose, ou un mot pour deux choses : le noter en section 8 et le résoudre.
4. Un mot refusé se note dans le tableau « Mots refusés dans l'interface » ; un nom de la colonne « Dans le code » doit exister dans le code : un test le vérifie à chaque commit (`tests/test_ontologie.py`).
5. Toute **classe** nouvelle du domaine ou de l'application doit figurer ici (nom en code) : le test refuse le commit sinon. Les classes d'avant ce contrôle sont figées dans `tests/ontologie.py` (`ONTOLOGY_TOLERATED`) ; la liste ne fait que baisser : en nommer une ici, c'est la retirer de la liste.
6. Les définitions disent **ce que c'est**, pas comment c'est enregistré (cela va dans `spec/technique/`).

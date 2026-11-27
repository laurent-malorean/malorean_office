# TODO

Suivi des étapes restantes, coché au fur et à mesure. Détail et décisions : `spec/etapes.md`.

## Lecture : finir l'affichage

- [x] 3. Puces et listes numérotées, imbricables
- [x] 4. Cases à cocher, citations, séparateurs, blocs de code
- [x] 5. Callouts au format Obsidian
- [x] 6. Barré, code dans la ligne, liens externes
- [x] 7. Liens vers une page du workspace (lien cassé si la page n'existe pas)
- [x] 8. Recherche dans un workspace

## Écriture

- [x] 9. Modifier tout le Markdown d'une page (refus si le fichier a changé entre-temps)
- [x] 10. Modifier le titre d'une page
- [x] 11. Créer un workspace
- [x] 12. Édition par blocs : modifier, insérer entre deux blocs, supprimer, monter, descendre
- [x] 13. Créer une page enfant depuis un endroit de la page

## Suppression

- [x] 14. Corbeille : supprimer avec les enfants, liens cassés, restaurer

## Compléments

- [x] 15. Menu « / » et bouton « + » (blocs et pages)
- [x] 16. Glisser-déposer un bloc
- [x] Tests du navigateur en Python (Playwright), dans le projet
- [x] 17. Titres sur fond bleu, toute la largeur
- [x] 18. Tab / Maj+Tab, raccourcis ⌘B ⌘I ⌘K, lien « [[ » ou « @ », types de callout, pages qui pointent ici
- [x] 19. Lignes vides
- [x] 20. Connexion par identifiant et mot de passe
- [x] 21. ChatGPT : GPT personnalisé avec Actions, clé d'API (docs/chatgpt.md)
- [x] 22. Callouts sur plusieurs lignes
- [x] 23. Une clé d'API = un workspace
- [x] 24. Ordre des pages enfants = ordre des liens dans la page parente
- [x] 25. Pages et blocs mêlés, sans liste « Pages » séparée
- [x] 26. Callouts identiques à Obsidian (titres, icônes, couleurs, repli, contenu riche)
- [x] 27. Serveur MCP pour un plugin ChatGPT (les GPT disparaissent le 11 décembre 2026)
- [x] 28-30. Avant la mise en ligne : sessions révocables, création de page en une étape, clé MCP masquée
- [x] 31. Propriétés des pages, comme dans Obsidian (texte ; la source d'une page)
- [x] 32. Pièces jointes (bloc qui ouvre le fichier, sans aperçu)
- [x] 33. Importer un PDF depuis son adresse (« /pdf », API, ChatGPT, MCP)
- [x] 34. Importer une page web depuis son adresse (import_page, set_transcript)
- [x] 35. Mise à jour en direct des pages ouvertes (server-sent events)
- [x] 36. Historique des pages (git) : versions signées, consulter, restaurer
- [x] 37. Déplacer une page sous une autre (web et MCP)
- [x] 38. Pages en JavaScript : import par un navigateur, en option (WIKI_IMPORT_NAVIGATEUR)
- [x] 39. Liens écrits par ChatGPT : corrigés à l'écriture, sous-page rangée sous un titre, diagnostic à la lecture
- [x] 40. ChatGPT : modifier une section, ajouter sous un titre, pertes signalées, renommer, corbeille, restaurer
- [x] 41. Une clé d'API pour plusieurs workspaces (wiki-cle workspaces, list_workspaces)
- [x] 42. Corbeille : suppression définitive (une ou plusieurs pages, avec confirmation, web seulement)
- [x] 43. Un dossier par outil dans chaque workspace (wiki/), migration au démarrage
- [x] 44. Cartes mentales (première version)
- [x] Cartes mentales : réordonner les frères, titres mis en forme et liens, mise à jour en direct, Ctrl+Z, replier une branche, couleurs, export PNG
- [x] 45. Kanban (interface)
- [x] ~~Kanban : outils pour ChatGPT~~ — sans objet : le type de page Kanban est retiré (le CRM le remplace)
- [x] Cartes mentales : le titre se lit aussi dans la ligne « # Titre » du corps quand « title: » est absent (format commun avec Malorean Notes)
- [x] Cartes mentales, fichier iso avec Malorean Notes : l'enregistrement ne perd aucune ligne hors format et ne réécrit que ce que le geste change (cas de conformité : l'exemple complet de Notes) ; les positions des racines ne sont écrites que si elles diffèrent de celles par défaut
- [x] Cartes mentales, palette de Notes : les 10 couleurs du CRM (mêmes noms et valeurs hexadécimales, une valeur pour les deux thèmes, fond à 18 %) ; « cyan » s'affiche en turquoise ; une couleur inconnue reste dans le fichier
- [x] Cartes mentales, titre iso avec Malorean Notes : une carte nouvelle s'écrit avec la ligne « # Titre » et sans « title: » ; renommer change cette ligne (et « title: » seulement s'il existe)
- [ ] Cartes mentales : branches des deux côtés de la racine, recherche dans la carte, flèches du clavier, boutons + enfant / + frère sur écran tactile, liste ↔ carte
- [ ] Sauvegarde hors du Pi (envoi du dépôt git ailleurs)

## CRM

Détail et décisions : `spec/crm.md`. Cinq livrables, chacun utilisable seul, dans cet ordre.

- [x] 46. CRM — personnes et actions
  - [x] Type de page « CRM » : « /crm » demande un nom, crée le CRM à l'endroit de la commande (personnes sans entreprise : NODATA ; sa page arrive avec le 48) ; plusieurs CRM par workspace, indépendants
  - [x] Type de page « personne » : prénom et nom obligatoires, autres champs facultatifs (fonction, e-mail, téléphone, LinkedIn, notes) ; deux personnes d'un même CRM ne portent pas le même nom
  - [x] Format Markdown de la personne : propriétés, notes, `## Actions` et `### date · sens · statut · titre` avec ses informations en commentaire ; relu tel quel depuis Obsidian
  - [x] Action : sens IN/OUT, statut, date (`2026-10-26`, aujourd'hui par défaut), titre, canal, description ; auteur et entreprise fixés par le wiki
  - [x] Statuts : IN naît en TODO ; OUT au choix, Done par défaut ; passage libre d'un statut à l'autre
  - [x] Créer, modifier, supprimer (avec confirmation) une action ; un seul fichier modifié, une version
  - [x] Page CRM : liste des personnes, recherche par nom, « Nouvelle personne »
  - [x] Fiche personne : détail modifiable, actions en cours puis terminées, chaque groupe du plus récent au plus ancien ; boutons « + IN » et « + OUT »
  - [x] Fenêtre action : création et modification, titre saisi d'office, Entrée enregistre
  - [x] Mise à jour en direct d'une fiche ouverte, historique, recherche du wiki, corbeille d'une personne avec ses actions
  - [x] Une page CRM ou personne n'a pas de sous-pages autres que celles du CRM
  - [x] Spec technique à jour (le manuel ne décrit pas les types de page)
- [x] 47. CRM — Kanban des actions
  - [x] Sortir du Kanban une partie « tableau » commune (colonnes de cartes, glisser-déposer, carte lâchée signalée), reprise par le Kanban (colonnes modifiables, tableau enregistré entier) et par le CRM (colonnes fixes = statuts, lâcher = changer le statut) ; le Kanban ne change pas de comportement (ses tests le vérifient)
  - [x] Sur la page CRM, une colonne par statut : TODO, Progress, WaitingFor, Done, Cancel
  - [x] Glisser une action d'une colonne à l'autre change son statut (fichier de la personne seul, version vérifiée)
  - [x] Done et Cancel : seulement les 30 derniers jours
  - [x] Dans chaque colonne, par date, la plus ancienne d'abord ; action en cours en retard marquée
  - [x] Carte : date, sens, titre, personne (entreprise) ; un clic ouvre la fenêtre de l'action
  - [x] Calculé à l'affichage, jamais écrit dans un fichier ; mise à jour en direct
- [x] Rangement par dossiers : sous un CRM, un dossier Personnes et un dossier Actions (Entreprises avec le 48), une page par fiche ; une action est une page (champs en propriétés, description en texte, pièces jointes comme toute page), ouverte depuis sa fenêtre ; supprimée, elle va à la corbeille
- [x] CRM — commentaires sur une action (signés et datés par le wiki)
- [x] 48. CRM — entreprises
  - [x] Type de page « entreprise » : nom obligatoire, autres champs facultatifs (site, secteur, adresse, téléphone, notes) ; deux entreprises d'un même CRM ne portent pas le même nom
  - [x] NODATA : toujours présente, ni renommée ni supprimée (pas une page : l'absence d'entreprise)
  - [x] Rattacher une personne à une entreprise à sa création ou après ; sans entreprise, NODATA
  - [x] Changer d'entreprise : nouvelle entreprise et date, l'ancienne gardée dans le parcours ; un seul fichier modifié
  - [x] Fiche entreprise : détail modifiable, personnes par ordre alphabétique avec leurs 10 dernières actions et « Toutes les actions », « Nouvelle personne » rattachée
  - [x] « Anciens contacts » (replié) : personnes passées par l'entreprise et leurs actions faites pendant ce temps
  - [x] Page CRM : liste des entreprises, « Nouvelle entreprise »
  - [x] E-mail déjà connu signalé sur la fiche de la personne (lien vers l'autre), sans bloquer
- [x] 49. CRM — gestes sur plusieurs fichiers
  - [x] Une intention = une version : tous les fichiers touchés enregistrés ensemble, en un commit
  - [x] Geste interrompu (coupure, arrêt du serveur) terminé au lancement suivant (journal du workspace)
  - [x] Supprimer une entreprise : corbeille, ses personnes passent à NODATA, leur parcours garde l'ancienne
  - [x] Restaurer une entreprise : ne rattache pas les personnes passées à NODATA
  - [x] `docs/migration.md` : rien à faire en production (le journal naît au premier geste)
- [x] 50. CRM — IA (MCP), peut avancer au fil des livrables
  - [x] Lire un CRM : personnes, entreprises, actions en cours
  - [x] Créer et modifier une personne, une entreprise ; changer d'entreprise
  - [x] Créer et modifier une action, changer son statut ; auteur = la clé d'API
  - [x] Aucune suppression définitive par une IA
  - [x] `docs/mcp.md` à jour dans le même commit

## Finitions

- [x] Mettre à jour le Manuel complet (ce qui est pris en charge)
- [x] Mettre à jour la liste simple des API
- [x] Mettre à jour les specs techniques

## Qualité du code

Audit du 28 octobre 2026 ; règles dans `spec/code.md`, vocabulaire dans `docs/ontology.md`. Chaque écart se traite en TDD.

- [x] 1. Test d'architecture : le sens des dépendances entre couches est vérifié automatiquement (au pré-commit)
- [x] 2. `api/ai_crm.py` : descendre la logique dans l'application (actions ouvertes par personne, « ne changer que ce qui est donné », date du jour par défaut) ; plus d'accès direct au dépôt
- [x] 3. Horloge injectée (port) : fin de `today()` / `now()` en dur dans l'application et l'API (`application/crm.py`, `application/kanban_comments.py`, `api/ai_crm.py`)
- [x] 4. `AddAction` et `UpdateAction` : paramètres regroupés (`NewAction`, `Action`) ; plus aucune fonction à plus de 6 paramètres, sauf `create_app` (tâche 6) et les deux outils MCP dont les paramètres sont le contrat
- [x] 5. 10 `except Exception` / `BaseException` : tous justifiés (6 nettoient puis relèvent, 4 sont des frontières qui journalisent ou écrivent l'échec) ; un test d'architecture interdit désormais d'avaler une erreur en silence
- [x] 6. Découper les assemblages géants : `create_mcp` (outils rangés par sujet), `create_app` (connexion, en-têtes de sécurité, vie de l'application à part), `page_routes` et `crm_routes` ; plus aucune fonction de plus de 60 lignes, vérifié par le test d'architecture
- [x] 7. Complexité : les 4 fonctions au-dessus de 10 sont simplifiées (`block_out`, `read_board`, `rebase_links`, `restore_page`) ; C901, PLR0912 et PLR0913 sont contrôlés au pré-commit (limites dans `pyproject.toml`)
- [x] 8. `web/app.js` (1 083 lignes) : découpé par sujet en 8 modules (405 lignes pour l'assemblage) ; le test d'architecture limite les fichiers source à 600 lignes
- [x] 9. Refaire `docs/rapport_archi.md` : refait le 28 octobre sur des mesures (tests, charge à 10 000 et 100 000 pages, couverture), chaque constat du 23 octobre revérifié ; reste ouvert : un seul verrou d'écriture pour tous les workspaces, déplacement à 2,45 s à 100 000 pages

- [x] 10. Un verrou d'écriture par workspace (trouvé en refaisant le rapport d'architecture) : le déplacement d'une page à 100 000 pages (2,45 s) ne bloque plus les écritures des autres workspaces ; test `test_write_locks.py`

- [ ] 11. Réduire les 18 fonctions JavaScript de plus de 60 lignes (`JS_TOLERATED` dans `tests/architecture.py`) : `attachBlockEditor` (406), `attachMindMap` (387), `edit` (303), `attachKanban` (155), `createPageTools` (133)… ; à chaque réduction, retirer l'entrée de la liste (le contrôle les fige à leur longueur)

## Mutualiser ce qui est écrit deux fois

Relevé du 2 novembre 2026 (blocs répétés repérés par script, puis relus) ; un commit par tâche, sans changer le comportement, les tests existants servent de filet.

- [x] 1. Format des commentaires et des checklists en Markdown : une seule lecture et une seule écriture (domaine Kanban), utilisées par le Kanban et par les actions du CRM ; corrige au passage la ligne vide d'un commentaire d'action, perdue à la relecture
- [x] 2. Écriture d'un fichier secret (temporaire, `chmod 600`, remplacement) : une seule fonction pour `accounts.py`, `api_keys.py` et `revoked_sessions.py`
- [x] 3. Saisie sur place (Entrée valide, Échap annule, sortie du champ valide) : un composant pour `crm-parts.js`, `kanban-view.js` et `properties.js`
- [x] 4. Date et heure au format « AAAA-MM-JJ HH:MM » : un module de dates pour `kanban.js`, `crm-parts.js` et `crm-model.js`
- [x] 5. Fenêtres modales (clic sur le fond qui ferme, ouverture) : un `modale()` pour `confirm.js`, `crm-parts.js` et `kanban.js`
- [x] 6. Petits doublons : ligne d'une personne dépliable (`crm-lists.js`), recherche sans accents (`block-model.js`, `crm-model.js`), adresse http/https (`web_browser.py`, `web_fetch.py`)

## Kanban et CRM : reprendre le meilleur de l'un pour l'autre

Décidé le 2 novembre 2026 ; un commit par tâche. Détail : `spec/spec-fonctionnelles.md` (§ 2.10 Kanban) et `spec/crm.md`.

- [x] 1. Kanban — échéance facultative sur une carte, avec les pastilles « En retard de N jours » et « À faire aujourd'hui » du CRM (jamais pour une carte de la dernière colonne)
- [x] 2. Kanban — recherche d'une carte par mot (titre, description), sans compter majuscules ni accents
- [x] 3. Kanban — tags colorés, plusieurs par carte, créés depuis la carte, avec filtre par tag
- [x] 4. CRM — ajout rapide : un champ « titre » en bas de colonne, Entrée crée et enchaîne (date du jour, sens OUT, personne choisie dans la liste)
- [x] 5. CRM — ordre des cartes à la main dans une colonne, qui passe avant l'ordre par date
- [x] 6. Mutualiser entre Kanban et CRM : les repères d'une carte (description, checklists, commentaires) écrits dans `kanban-view.js` et `crm-cards.js`
- [x] 7. Mutualiser : la pastille d'échéance (« En retard de N jours », « À faire aujourd'hui », la date) construite à part par le Kanban et le CRM
- [x] 8. Mutualiser : les gestes sur les checklists et les commentaires (`kanban.js`, `checklistActs` de `crm-parts.js`) ; raccourcit aussi `attachKanban`
- [x] 9. Mutualiser : le squelette d'une colonne (titre et compteur, liste de cartes, bouton d'ajout) de `kanban-view.js` et `crm-board.js`

## Étapes libres du CRM et personne facultative

Décidé le 2 novembre 2026 ; un commit par tâche.

- [x] 1. Personne facultative : une action peut n'avoir personne (ajout rapide, fenêtre, MCP ; on la donne ou on la retire après coup) ; son entreprise est alors NODATA
- [x] 2. Étapes libres, côté serveur : chaque CRM a sa liste d'étapes entre TODO et Done (Progress et WaitingFor par défaut) ; ajouter, renommer, supprimer (les actions repartent en TODO), réordonner
- [x] 3. Étapes libres, à l'écran : colonnes du Kanban du CRM tirées de la liste, « + Ajouter une étape », renommer au clic, supprimer avec confirmation, glisser les colonnes ; la pastille « en cours » compte toutes les étapes d'entre les deux

## CRM — enregistrement à chaque geste

Décidé le 3 novembre 2026.

- [x] 1. Le panneau d'une action existante s'enregistre à chaque geste, comme une carte de Kanban (statut, date, canal, personne, projet, sens au changement ; titre à Entrée ou en sortant du champ ; description en sortant du champ ; checklists et commentaires tout de suite) ; plus de bouton « Enregistrer » sur une action existante (il reste pour créer une action) ; un commentaire écrit mais pas ajouté l'est à la fermeture
- [x] 2. Dans la liste des personnes à choisir (ajout rapide, fenêtre d'une action), chaque personne avec son entreprise (NODATA si elle n'en a pas)

## CRM — sens facultatif, couleur et tags d'une action

Décidé le 4 novembre 2026 ; un commit par tâche.

- [x] 1. Sens facultatif : une action peut n'avoir aucun sens (par défaut à la création, ajout rapide compris) ; elle naît alors au statut de sa colonne (TODO sinon) ; on donne ou retire le sens après coup (clic sur le sens choisi) ; carte sans repère de sens ; MCP
- [x] 2. Couleur d'une action : une couleur facultative, celles des projets, choisie dans la fenêtre de l'action, visible sur la carte ; MCP
- [x] 3. Tags d'une action : plusieurs par action, en plus du projet, ajoutés depuis la fenêtre, montrés sur la carte ; sous la recherche, un bouton par tag du CRM filtre le Kanban et « Ma semaine » ; MCP

## Nettoyage du code en double (revue du 2 novembre 2026)

Chaque tâche est un commit, tests d'abord, sans changer ce que voit l'utilisateur (sauf les deux premières, qui corrigent un défaut).

- [x] 1. Une checklist écrite après les commentaires d'une action du CRM était perdue : le texte d'une carte et d'une action se lit pareil, dans n'importe quel ordre de ses parties
- [x] 2. Toucher au commentaire de quelqu'un d'autre répondait « tableau refusé » : le message dit « commentaire refusé »
- [x] 3. Deux fonctions `colorLabel` de même nom (`config.js`, `crm-colors.js`) pour deux comportements : en renommer une ; la couleur grise par défaut d'un projet, écrite 3 fois, est rangée avec la palette
- [x] 4. La réponse « enregistré » du serveur est décrite 3 fois (Kanban, CRM, cartes mentales) : une seule description
- [x] 5. Signer et dater les commentaires : une seule fonction pour la carte et pour l'action
- [x] 6. Saisie d'un texte sur une ligne (Entrée valide, Échap annule) : un seul composant (`inlineInput`, `nameInput`, ligne d'ajout rapide)
- [x] 7. Texte mis en forme qu'on modifie, avec la dictée : un seul composant (description d'une carte, notes d'une fiche)
- [x] 8. « Ma semaine » : utiliser le squelette de colonne partagé
- [x] 9. Doublons du serveur relevés par la revue (contrôle du type d'une page, suppressions en plusieurs étapes…) : les revérifier un par un avant d'y toucher : le contrôle « n'est pas une action » (4 copies), la page du projet d'une action, le type d'une page, les modèles de checklist et de commentaire de l'API (2 copies) et la suppression en plusieurs étapes (2 copies) étaient réels et sont faits ; le nettoyage d'un texte (`" ".join(x.split())`) n'est pas une vraie copie (un idiome d'une ligne), laissé tel quel

## CRM — retard des actions

Détail : `spec/crm.md` (§ 2.0). Une action en cours est en retard à partir du jour qui suit sa date ; « à faire aujourd'hui » le jour même ; jamais pour Done ni Cancel.

- [x] 17. Retard — règles sans écran (`crm-model.js`, testées avec `node --test`) : jours de retard, à faire aujourd'hui, nombre d'actions en retard, libellés (« En retard de 1 jour », « de 3 jours »), bannière « N actions en cours · M en retard »
- [x] 18. Retard — sur le Kanban des actions : pastille rouge « En retard de N jours » et fond léger, pastille orange « À faire aujourd'hui », chiffre rouge dans l'en-tête de chaque colonne, mention dans la bannière ; tests navigateur

## CRM — projets

Détail : `spec/crm.md` (§ 1.6, § 2.0). Un projet : un nom et une couleur parmi 20, jamais deux fois la même dans un CRM ; une action a un seul projet ou aucun ; le Kanban se filtre par projets (cumulables). Les IA : dans un second temps.

- [x] 51. Projets — règles et stockage : fiche « projet » (dossier Projets), 20 couleurs uniques par CRM, 20 projets au plus, nom unique ; créer, renommer, changer la couleur, supprimer (ses actions passent à « Sans projet », geste journalisé)
- [x] 52. Projets — API et onglet « Projets » : liste (couleur, nom, actions en cours et en retard), nouveau projet, renommer, couleur (les prises grisées), supprimer avec confirmation
- [x] 53. Projet d'une action — le champ « projet » (un seul), la liste déroulante dans la fenêtre de l'action, le projet sur la carte du Kanban
- [x] 54. Filtre du Kanban par projets — « Tous les projets » et un bouton arrondi par projet, cumulables ; la nouvelle action reprend le projet filtré (s'il n'y en a qu'un)
- [ ] 55. Projets — outils MCP pour les IA (créer un projet, rattacher une action) ; `docs/mcp.md` à jour dans le même commit

## CRM — retours d'usage

Ordre voulu : du plus simple au plus gros. Chaque tâche : ontologie, test, code, un commit.

- [x] 56. Kanban — le plus en retard en haut de chaque colonne (puis les « à faire aujourd'hui », puis les autres par date) : déjà vrai, chaque colonne est triée de la date la plus ancienne à la plus récente (test existant)
- [x] 57. Onglet Entreprises — le bouton « Ajouter une entreprise » à droite (comme « Ajouter une personne »), et une recherche d'entreprise, sur le modèle de l'onglet Personnes
- [x] 58. Fenêtre de l'action — 30 % plus large, description une fois et demie plus haute
- [x] 59. Onglet Entreprises en arbre dépliable : niveau 1 l'entreprise, niveau 2 ses personnes, niveau 3 les actions en cours de chaque personne (une par ligne), avec les actions en retard et à faire aujourd'hui mises en avant
- [x] 68. Kanban du CRM — sur un grand écran, les colonnes s'élargissent jusqu'à deux fois leur largeur de laptop (272 px → 544 px au plus), sans jamais dépasser la largeur de l'écran ; sur un laptop, rien ne change
- [x] 69. Fenêtre de l'action — à côté du nom de la personne, un lien « Copier l'e-mail » (seulement si la personne a un e-mail) qui le copie dans le presse-papiers
- [x] 70. Actions — des checklists comme dans un Kanban (plusieurs, des éléments à cocher, l'avancement) dans le panneau de l'action, enregistrées avec « Enregistrer », écrites dans la page après la description ; l'avancement (« 1/2 ») sur la carte ; une IA qui modifie une action les garde
- [x] 71. Projets — 10 couleurs bien distinctes (plus 20) que plusieurs projets peuvent partager, plus de limite de projets ; à la création, la moins utilisée ; les anciennes couleurs s'affichent comme la plus proche
- [x] 72. Historique — un workspace ignoré par le dépôt du code a son propre historique ; restaurer une version demande de taper « OUI » dans une fenêtre de confirmation (OK inactif avant, « Annuler » ferme)

## CRM — améliorations

Décidées avec toi ; pas retenues pour l'instant : actions récurrentes, projets pour les IA (55), dictée, suppression/renommage par les IA.

- [x] 60. IA — les retards : la lecture d'un CRM dit quelles actions sont en retard (de combien de jours) et lesquelles sont à faire aujourd'hui ; `docs/mcp.md` à jour dans le même commit
- [x] 61. Kanban — Done et Cancel n'affichent que les 10 plus récentes ; un lien « Voir tout » mène à une page dédiée qui les liste toutes
- [x] 62. Vue « Ma journée » : les actions en retard et à faire aujourd'hui de tous les CRM, au même endroit
- [x] 63. Historique d'une action : qui a changé son statut ou sa date, et quand
- [x] 64. Kanban — recherche d'une action par mot, filtre par personne et par entreprise (en plus des projets)
- [x] 65. Onglet Projets — un projet se déplie sur ses actions en cours (même arbre que les entreprises)
- [x] 66. Mode sombre — contrôle des couleurs des projets et des pastilles de retard (contraste), corrections
- [x] 67. Onglet « Ma semaine » dans chaque CRM : une colonne par jour, du lundi au dimanche (toujours les sept), plus une colonne « En retard » à gauche ; seulement les actions en cours (TODO, Progress, WaitingFor) ; mêmes cartes que le Kanban ; flèches semaine précédente et suivante, bouton « Aujourd'hui », jour courant mis en évidence ; même filtre par projets ; glisser une carte d'un jour à l'autre change sa date ; « + Ajouter une action » au pied de chaque jour avec la date préremplie
- [x] La couleur d'une action teinte toute sa carte (fond clair et bord de sa couleur ; le bord gauche reste celui de son sens ; la pastille de retard reste)
- [x] Ajout rapide : « Sans personne » proposé d'office à la première ouverture, puis la dernière personne choisie
- [x] Carte d'une action sans personne : la ligne de la personne reste vide (plus de « Sans personne · NODATA »), à la même hauteur

## Kanban rangé comme le CRM — une page par carte, code commun

Le Kanban et le CRM partagent le plus de code possible, sans dégrader sa qualité. Mesure de départ (lignes de code propres aux deux fonctions, communes / totales) : CRM 798 / 4 241 (18,8 %), Kanban 798 / 1 253 (63,7 %).

- [x] Corps d'une carte commun : description, checklists, commentaires, tags, rang et couleur écrits pareil par une carte de Kanban et une action du CRM ; signature des commentaires d'une page commune (aucun changement de comportement)
- [x] Kanban : une page par carte sous le tableau, colonnes dans la page du tableau ; chaque geste n'écrit que la carte touchée (et le rang de ses voisines) ; colonne renommée ou supprimée en un geste ; ancien tableau rangé en pages à sa première ouverture ; plus de fusion du tableau ; écran, spec, migration, tests
- [x] IA : outils dédiés pour le Kanban (lire un tableau, ajouter, modifier, déplacer une carte) ; `docs/mcp.md`
- [x] Mesurer de nouveau la part de code commun — règle fixée : un module qui n'existe que pour les cartes et les actions compte comme commun, le code général du wiki n'est compté nulle part. Avant : 676 lignes communes, CRM 17,6 % (3 846), Kanban 58,9 % (1 148). Après : 753 lignes communes, CRM 19,6 % (3 850), Kanban 46,6 % (1 617) ; le Kanban a grandi (une page par carte, routes par carte, outils IA, file d'enregistrement)

## Kanban et CRM — mettre en commun ce qu'ils font pareil

Ce que le Kanban et le CRM font de la même façon passe par le même code (sans changement de comportement visible, sauf indiqué).

- [x] Une page vérifiée d'après son type (tableau, carte, CRM, personne, entreprise, action, projet) et les cartes ou les actions lues en laissant de côté celles rendues illisibles, par les mêmes fonctions ; une action supprimée pendant la lecture du CRM est laissée de côté, comme une carte
- [x] La fenêtre d'une action du CRM enregistre geste par geste par la même file que le Kanban : sans réponse du serveur, le geste repart avec le suivant ; refusé, l'écran est relu
- [x] Mesurer de nouveau la part de code commun (même règle que la mesure précédente). Avant : 753 lignes communes, CRM 19,6 % (3 850), Kanban 46,6 % (1 617). Après : 825 lignes communes, CRM 21,1 % (3 910), Kanban 50,8 % (1 625) ; le CRM compte maintenant la file d'enregistrement du Kanban

## Planning mensuel (décidé avec toi, pas commencé)

Une commande « /task_monthly » du menu « / » de l'éditeur, dans n'importe quelle page : elle crée une **nouvelle page** (sous la page courante) titrée « AAAA-MM. Task » (ex. « 2026-11. Task »), après avoir demandé le mois (par défaut le mois à venir). Si la page existe déjà, on ne l'écrase pas.

- [x] 73. Colonnes dans une page : un séparateur propre au wiki (`:::colonnes` / `::: colonne Titre` / `:::`), lu et écrit par le wiki, repli en listes à la suite hors du wiki et sur petit écran
- [x] 74. « /task_monthly » : page « AAAA-MM. Task » : « Month » (niveau 2) avec 3 colonnes (Début mois, Fin mois, Sans récurrence) ; « Week » avec une sous-section par semaine qui touche le mois, même à cheval, 5 colonnes lundi à vendredi ; « Days » et « Tasks » avec 5 cases vides chacun ; aucune tâche par défaut

## Dictée vocale

Saisir à la voix dans les champs de texte (description d'une action CRM, notes, carte et commentaires Kanban, Markdown d'une page, bloc de page) ; sur Mac, iPhone et iPad, dans Safari comme depuis l'écran d'accueil. Premier moteur : la reconnaissance du navigateur, texte en direct. Essai : `poc/` (non commité).

- [x] 11. Dictée — règles d'insertion, sans écran (`dictation-model.js`, testées avec `node --test`) : position du curseur, sélection remplacée, espaces, majuscule après une fin de phrase
- [x] 12. Dictée — moteur du navigateur et bouton micro, accrochés aux champs : description d'une action CRM, notes d'une fiche, description et commentaires d'une carte Kanban, Markdown d'une page ; relance si le navigateur coupe ; message clair quand il refuse (écran d'accueil de l'iPhone) ; faux moteur dans les tests navigateur
- [x] 13. Dictée — dans un bloc de page : le bouton ne doit pas faire perdre le focus au champ, sinon le bloc s'enregistre et se ferme en pleine dictée
- [ ] Essai réel avant toute mise en production : la dictée sur iPhone et iPad (Safari, puis depuis l'écran d'accueil), sur le Mac en HTTPS local (`docs/lancer.md`, « Essayer le wiki depuis un téléphone »)
- [x] 15. Dictée — l'état sous le champ (micro ouvert, voix entendue, erreur qui reste écrite, indication quand le micro ne s'ouvre pas), le texte d'une erreur inconnue du navigateur affiché ; le bouton ne bloque plus le tap sur iOS (plus de `preventDefault` sur `pointerdown`, plus de capture du pointeur)
- [x] 16. Dictée — une session où rien n'a été entendu le dit (« Aucune voix entendue… »), y compris le « aborted : no speech detected » de Safari ; un silence après avoir parlé reste silencieux
- [ ] Essai réel : sur iPhone (Safari), « rien, aucun texte » ; sur Mac Safari, « La dictée s'est arrêtée (aborted) » ; Firefox : pas de bouton (pas de reconnaissance vocale). Déployer `web/` sur le Pi, réessayer, et lire la ligne d'état et le texte de l'erreur
- [ ] 14. Whisper sur le Pi (moteur serveur), pour les navigateurs où la reconnaissance du navigateur manque (Firefox) ou échoue (Safari) ; à mesurer d'abord sur le Pi, avec une dictée réelle en français (le script d'essai a été supprimé du dépôt : à refaire)

## Corbeille — liens

- [x] Une page supprimée définitivement : ses liens (et ceux vers ses pages enfants) sont retirés des autres pages ; une ligne qui n'était que le lien disparaît, un lien dans un texte devient du texte

## Kanban — retiré, le CRM le remplace

- [x] Retirer le type de page Kanban : plus de « /kanban », d'écran du tableau, de routes ni d'outils pour les IA ; une ancienne page Kanban et ses cartes s'ouvrent comme des pages ordinaires ; le code partagé avec le CRM reste ; ontologie (et la raison du choix), spec, architecture, `docs/mcp.md`, `docs/migration.md`, tests

## Ouverture du wiki

- [x] Le wiki ouvert sans workspace dans son adresse revient au dernier workspace ouvert sur l'appareil (le premier par ordre alphabétique la première fois, ou s'il n'existe plus)

## Images et dépôt de fichiers

- [x] Bloc image : une image jointe s'affiche dans la page (en grand au clic), enregistrée comme image (Obsidian l'affiche) ; un ancien lien vers une image s'affiche de même ; une autre pièce jointe est une bande sur toute la largeur ; fichiers glissés depuis l'ordinateur (entre deux blocs, sinon à la fin) ou collés

## Liens collés

- [x] Une adresse internet collée dans un bloc devient un lien cliquable (`<adresse>`, ou `[texte](adresse)` sur un texte sélectionné) ; pas dans du code ni là où un lien s'écrit déjà

## CRM iso avec MALOREAN_NOTES

Rendre le CRM du wiki identique, pour le **format des fichiers** et le **fonctionnel**, à celui de MALOREAN_NOTES (la référence) : un dossier de CRM copié de l'un à l'autre marche sans conversion. Contrat : `docs/format-crm.md` ; exemple commun : `tests/fixtures/crm-iso/`. Lecture tolérante de l'ancien format, écriture du seul nouveau (procédure dans `docs/migration.md`). Chaque tâche : ontologie d'abord, test qui échoue, code, suite verte, un commit.

Décisions : plusieurs personnes par action ; commentaire sans auteur ni signature (plus de règle « on ne modifie que les siens ») ; « Ma journée » gardée ; retirés : sens IN/OUT, auteur, propriété `entreprise` d'une action, historique des changements d'une action, pastilles de compteurs au bout des onglets, page « Voir tout » d'un statut terminé ; ajoutés : notes liées, tags sur CRM / entreprise / personne / projet, filtre par tag.

- [x] Ontologie, document du format commun (`docs/format-crm.md`) et dossier d'exemple commun
- [x] Titre d'une fiche et du CRM en premier titre `#` du texte (plus de propriété `title` ; `title` lu en repli, jamais réécrit) ; un dossier de fiches n'est plus une page : le wiki marche sans, n'en crée plus, lit les anciens
- [x] `tags` et `etapes` écrits en liste YAML (lus aussi en chaîne à virgules) ; `etapes: []` = aucune étape, absente = Progress puis WaitingFor
- [x] Liste à cocher écrite `#### Liste à cocher : nom` (`#### Checklist : nom` lu aussi)
- [x] Commentaire écrit `- AAAA-MM-JJ HH:MM · texte`, sans auteur ; plus de signature ni de règle « on ne modifie que les siens » (domaine, API, MCP, interface)
- [x] Plusieurs personnes par action : domaine et format (`personnes: ['[[p]] · [[e]]']`, entreprise du moment ; `personne` lue en repli), cas d'usage (donner, retirer une personne), lecture du CRM, des fiches et de « Ma journée »
- [x] Plusieurs personnes par action : API et outils MCP (`docs/mcp.md`)
- [x] Plusieurs personnes par action : fenêtre de l'action (donner, retirer, copier les e-mails), cartes, ajout rapide, lignes d'action
- [x] Plusieurs personnes par action : filtres, onglets Personnes / Entreprises / Projets, « Ma semaine », recherche
- [x] Supprimer une personne : retirée de ses actions, qui restent ; supprimer une entreprise : les actions gardent l'entreprise du moment
- [x] Un geste ne change que le champ touché, octet pour octet ; test de conformité sur le dossier d'exemple commun (chargé, réécrit sans changement)
- [x] Retirer le sens IN/OUT d'une action (fonction et champ)
- [x] Retirer l'auteur et la propriété `entreprise` d'une action
- [x] Retirer l'historique des changements d'une action
- [x] Retirer les pastilles de compteurs au bout des onglets du CRM
- [x] Retirer la page « Voir tout » d'un statut terminé : « Afficher 10 de plus (N restantes) » au pied de la colonne
- [x] Notes liées d'une action (`notes: ['[[titre]]']`) : fenêtre, carte, liens entrants, recherche
- [x] Tags sur le CRM, une entreprise, une personne et un projet ; filtre par tag
- [x] Commande de conversion `wiki-convertir` (une fois par workspace de production) : à blanc par défaut (liste ce qu'elle changerait), `--appliquer` réécrit tous les CRM et toutes les cartes mentales au nouveau format en une version par workspace ; idempotente, refuse si le serveur écrit, jamais d'effacement, fichier illisible laissé tel quel et listé ; essai de bout en bout sur une copie d'un CRM à l'ancien format ; procédure de production dans `docs/migration.md`
- [x] Tests dans le navigateur, documentation finale (`spec/crm.md`, `docs/mcp.md`, `docs/migration.md`), vérification d'ensemble
- [ ] Plus tard : liens entrants des notes liées (une note montre les actions qui la listent en notes liées) et recherche globale du wiki dans les notes liées, les commentaires et les tags des actions

## Tableau de texte (bloc Markdown)

- [x] Un tableau Markdown s'affiche en vrai tableau (en-tête, lignes, alignement, mise en forme et liens dans les cellules) au lieu d'un paragraphe de barres ; le fichier reste octet pour octet ; recherche dans le texte des cellules ; Entrée ajoute une ligne dans un tableau en saisie ; ontologie, spec, tests

## Plus tard

- [x] Mise en ligne : Tailscale Funnel + `.env` (WIKI_SECURE_COOKIES) — voir docs/chatgpt.md

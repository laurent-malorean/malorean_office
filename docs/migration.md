# Migrer une instance en production

1. Arrêter le wiki (Ctrl+C dans la session tmux).
2. Sauvegarder les données :
   ```sh
   tar czf ~/wiki-sauvegarde-$(date +%Y%m%d-%H%M).tgz -C ~/wiki workspaces _SECRET .env
   ```
3. Copier le code depuis le Mac, sans les données :
   ```sh
   rsync -a src web pyproject.toml uv.lock lde@malorean.local:~/wiki/
   ```
4. Sur le Pi : `cd ~/wiki && uv sync --no-dev`
5. Redémarrer : `uv run --no-dev wiki`. Le wiki migre lui-même ses données au démarrage, si la version le demande.
6. Vérifier que les pages s'affichent.
7. Si les outils ont changé : actualiser le plugin ChatGPT.

## Migrations faites au démarrage

- **Un dossier par outil dans chaque workspace** : les pages d'un workspace passent de `workspaces/<ws>/` à `workspaces/<ws>/wiki/`, avec leurs pièces jointes, la corbeille et l'historique. Le journal du wiki affiche « Workspace « <ws> » rangé dans son dossier wiki/. » pour chacun. Un workspace qui a déjà son dossier `wiki/` n'est pas touché, même si un fichier `.md` a été posé à sa racine (sauf un fichier nommé `wiki.md` : c'est l'ancien rangement d'une page principale nommée « wiki »).

## Actions à faire à la main

- **Index par workspace** : les résumés des pages (`workspaces/.resumes-des-pages.json`, communs à tous les workspaces) sont remplacés par les index de chaque workspace, dans `workspaces/<ws>/.index/`. Au premier lancement, toutes les pages sont relues une fois (environ 2 s pour 10 000 pages sur un Mac). L'ancien fichier ne sert plus : le supprimer (`rm ~/wiki/workspaces/.resumes-des-pages.json`).
- **API du GPT retirée** : `/api/gpt` n'existe plus, seul le serveur MCP sert les IA. Supprimer le GPT personnalisé dans ChatGPT s'il en reste un, *Actualiser* le plugin (descriptions des outils retouchées), et retirer `WIKI_PUBLIC_URL` du `.env` : il ne sert plus.
- **CRM rangé par dossiers** : une personne est maintenant dans le dossier `personnes/` de son CRM, et chaque action est une page du dossier `actions/` (ses champs en propriétés). Un CRM créé avec la première version (personnes directement sous le CRM, actions écrites dans la fiche de la personne) n'est pas repris : le recréer. Rien à faire si l'instance n'a jamais eu de CRM.
- **Mots de passe de 12 caractères au moins** : les nouveaux mots de passe doivent faire 12 caractères ou plus. Les mots de passe existants restent valables, mais un mot de passe plus court est à changer, sur le Pi : `uv run --no-dev wiki-compte ajouter <login>`.

- **Projets du CRM** : rien à faire. Le dossier `projets/` d'un CRM naît avec son premier projet, et la propriété `projet` d'une action n'existe que pour une action qui a un projet : les CRM et actions existants restent valables tels quels.

- **Couleurs des projets** : la palette passe de 20 à 10 couleurs. Rien à faire : un projet qui avait une ancienne couleur (corail, ambre, citron, émeraude, menthe, cyan, ciel, indigo, pourpre, fuchsia) s'affiche avec la plus proche ; son fichier ne change que si on lui choisit une couleur.

- **Titre des cartes mentales** : rien à faire. Une carte écrite avant (titre dans la propriété `title:` seule) reste lisible telle quelle ; une carte nouvelle s'écrit avec la ligne « # Titre » et sans `title:`, et renommer une carte change cette ligne (et `title:` s'il existe). Une carte ancienne n'est pas convertie : son fichier ne change que si on la renomme.
- **Cartes mentales iso avec Malorean Notes** : rien à faire. Les cartes existantes restent lisibles telles quelles. À l'enregistrement, une carte ne perd plus ses lignes hors format (titre « # », paragraphes, tableaux…) et ne reçoit plus de positions de racines qu'elle n'avait pas ; sa palette passe de 6 à 10 couleurs (celles des projets du CRM) : l'ancienne couleur « cyan » s'affiche en turquoise, et une couleur inconnue reste écrite dans le fichier tant qu'on n'en choisit pas une autre.

- **Sens facultatif d'une action du CRM** : rien à faire. Une action sans sens n'a pas de propriété `sens` ; les actions existantes gardent le leur. *Actualiser* le plugin ChatGPT (`direction` devient facultatif dans `add_crm_action`).

- **Couleur d'une action du CRM** : rien à faire. Une action sans couleur n'a pas de propriété `couleur`. *Actualiser* le plugin ChatGPT (`color` dans `add_crm_action` et `update_crm_action`).

- **Tags d'une action du CRM** : rien à faire. Une action sans tag n'a pas de propriété `tags`. *Actualiser* le plugin ChatGPT (`tags` dans `add_crm_action` et `update_crm_action`).

- **Kanban rangé en pages, une par carte** : rien à faire. Un tableau existant (tout entier dans le texte de sa page) est rangé à sa première ouverture, par l'écran ou par une IA : une page par carte sous le tableau (`type: kanban-carte`), ses colonnes dans la propriété `colonnes` de la page du tableau, l'ancien texte retiré. Le rangement est enregistré dans l'historique ; interrompu, il est terminé au lancement suivant. Pour revenir en arrière : remettre la sauvegarde et l'ancien code (un tableau rangé ne se relit pas avec l'ancien code). *Actualiser* le plugin ChatGPT (instructions sur les tableaux Kanban retouchées).

- **Outils Kanban pour les IA** : rien à faire. *Actualiser* le plugin ChatGPT (nouveaux outils `create_kanban`, `read_kanban`, `add_kanban_card`, `update_kanban_card`, `move_kanban_card`).

- **Type de page Kanban retiré (le CRM le remplace)** : rien à faire. Une page de tableau (`type: kanban`) et ses cartes (`type: kanban-carte`) ne sont ni converties ni supprimées : elles s'ouvrent comme des pages ordinaires, texte et propriétés tels quels, les cartes en sous-pages. Pour les garder en actions, les recréer dans un CRM, puis mettre l'ancien tableau à la corbeille. Un geste Kanban interrompu (changement de colonnes, rangement d'un ancien tableau) n'est plus terminé au lancement : il reste noté, sans effet. *Actualiser* le plugin ChatGPT (outils `create_kanban`, `read_kanban`, `add_kanban_card`, `update_kanban_card`, `move_kanban_card` retirés ; `read_page` ne donne plus `kanban`).
- **Images jointes** : rien à faire. Une image jointe désormais s'écrit `![photo.png](page/photo.png)` (Obsidian l'affiche) ; une image jointe avant reste `[photo.png](…)` dans son fichier et s'affiche quand même comme image.

- **Format commun des CRM (titre `#`, dossiers sans page)** : rien à faire. Le titre d'un CRM ou d'une fiche est désormais son premier titre `#` (plus de propriété `title`) ; une fiche écrite avant garde son `title:` tant qu'elle n'est pas réécrite : le titre passe alors dans le texte, au prochain geste qui l'enregistre (étapes changées pour le CRM, entreprise changée pour une personne, action modifiée, titre ou notes d'une fiche modifiés). Les dossiers `entreprises/`, `personnes/`, `actions/`, `projets/` n'ont plus de page : le wiki n'en crée plus, et lit encore celles d'un ancien CRM (elles restent, sans effet). Format décrit dans `docs/format-crm.md`.

- **Listes, listes à cocher et commentaires du format commun** : rien à faire. `tags` et `etapes` s'écrivent en liste (`tags: [a, b]`), une liste à cocher `#### Liste à cocher : nom`, un commentaire `- AAAA-MM-JJ HH:MM · texte` sans auteur ; l'ancienne écriture (chaîne à virgules, `#### Checklist : nom`, `- **auteur** · date · texte`) est lue, et remplacée à la prochaine écriture de la fiche. Il n'y a plus de signature ni de règle « on ne modifie que ses commentaires » : une IA qui écrit un commentaire (`replace_page`, `append_to_page`) donne sa date. *Actualiser* le plugin ChatGPT (descriptions retouchées).

- **Plusieurs personnes par action du CRM** : rien à faire. Une action s'écrit `personnes: ['[[jean-dupont]] · [[acme]]', '[[marie-durand]]']` (l'entreprise après « · » est celle de la personne au moment où elle a été donnée ; sans « · », NODATA ; propriété absente : aucune personne). Les anciennes propriétés `personne` et `entreprise` d'une action sont lues (la personne, avec l'entreprise de l'action) et remplacées par `personnes` à la prochaine écriture de l'action. *Actualiser* le plugin ChatGPT : `add_crm_action` prend `crm` et `persons` (au lieu de `person`) ; `update_crm_action` prend `persons` ; `read_crm`, `read_crm_person` et `read_crm_company` donnent `persons` (au lieu de `person`, `person_page` et `company`).

- **Sens, auteur, historique, pastilles et « Voir tout » retirés du CRM** : rien à faire. Les propriétés `sens`, `auteur` et `entreprise` d'une action (ancien format) ne veulent plus rien dire : elles sont ignorées à la lecture et **gardées telles quelles** dans le fichier, sans effet, comme toute propriété inconnue (le wiki ne les écrit plus ; seule `personne` est remplacée par `personnes` à la prochaine écriture de l'action). Une action naît au statut de sa colonne (TODO sinon) : plus de « IN naît en TODO, OUT en Done ». L'historique d'une action (changements de statut et de date) n'existe plus (la route `crm-action-history` est retirée) ; l'historique des versions du wiki, lui, reste. Une colonne terminée montre 10 actions et « Afficher 10 de plus ». *Actualiser* le plugin ChatGPT : `direction` retiré de `add_crm_action` et `update_crm_action`, `direction` et `author` retirés des réponses de `read_crm`, `read_crm_person` et `read_crm_company`.

- **Notes liées et tags des fiches du CRM** : rien à faire. Une action peut porter `notes: ['[[titre de la note]]']`, le CRM, une entreprise, une personne et un projet `tags: [a, b]` : propriétés facultatives, absentes tant qu'on n'en donne pas. *Actualiser* le plugin ChatGPT (`notes` dans `add_crm_action` et `update_crm_action` ; `notes` dans les réponses de `read_crm`, `read_crm_person` et `read_crm_company`).

## Convertir les CRM et les cartes mentales au nouveau format (une fois par workspace)

Le CRM et les cartes mentales se lisent et s'écrivent au format commun avec MALOREAN_NOTES (`docs/format-crm.md`). Le wiki lit encore l'ancien format et le remplace fiche par fiche, à chaque écriture ; la commande `wiki-convertir` le fait **d'un coup** pour un workspace (utile avant de copier un dossier de CRM vers l'autre logiciel, ou pour ne plus avoir de fichier à l'ancien format). Elle n'est pas obligatoire pour que le wiki marche.

Ce qu'elle change : le titre d'une fiche (`title:` → ligne `# Titre` après l'en-tête) ; une action reçoit `personnes: ['[[personne]] · [[entreprise]]']` (l'entreprise de l'ancienne propriété `entreprise` de l'action, NODATA sans `·`) à la place de `personne` ; les propriétés `sens`, `auteur` et `entreprise` de l'action **restent dans le fichier**, sans effet (le dossier converti ne diffère du format cible que par ces propriétés en plus) ; `tags` et `etapes` en listes YAML ; `#### Checklist : nom` → `#### Liste à cocher : nom` ; `- **auteur** · date · texte` → `- date · texte` ; une carte mentale reçoit sa ligne `# Titre` (sa propriété `title:` reste) et sa couleur `cyan` devient `turquoise`. Les propriétés et le texte inconnus sont gardés octet pour octet. Elle ne touche ni aux pages ordinaires, ni aux pages de dossier `crm-dossier` d'un ancien CRM (laissées en place : elles ne gênent rien), n'efface aucun fichier, et laisse telle quelle une fiche qu'elle ne sait pas lire (elle la liste à la fin).

Procédure, sur le Pi, pour chaque workspace (`<ws>`) :

1. **Arrêter le wiki** (Ctrl+C dans la session tmux). La commande refuse de tourner si elle voit le serveur écrire (fichier temporaire, geste interrompu, fichier modifié depuis moins de 30 secondes) ; un geste interrompu se termine au lancement du wiki : lancer le wiki une fois, l'arrêter, puis reprendre ici.
2. **Sauvegarder** : `tar czf ~/wiki-sauvegarde-$(date +%Y%m%d-%H%M).tgz -C ~/wiki workspaces _SECRET .env`
3. **Mettre à jour le code** (voir plus haut), puis `cd ~/wiki && uv sync --no-dev`.
4. **Essai à blanc** (ne modifie rien) : `uv run --no-dev wiki-convertir <ws>`. Il dit combien de fichiers seraient convertis par sorte (CRM, entreprise, personne, projet, action, carte mentale), donne un exemple de chaque changement et liste les fichiers illisibles. Relire l'exemple ; relancé sur un workspace déjà converti, il répond « Rien à convertir ».
5. **Appliquer** : `uv run --no-dev wiki-convertir <ws> --appliquer`. La conversion est enregistrée en **une version** de l'historique du workspace (« Conversion au format commun des CRM et des cartes mentales », auteur « conversion »), précédée d'une version « Avant la conversion » qui garde l'état d'avant. `--tous` fait tous les workspaces d'un coup.
6. **Redémarrer** (`uv run --no-dev wiki`) et vérifier : ouvrir un CRM (mêmes actions, personnes, commentaires, tags), une carte mentale, et relancer la commande à blanc (« Rien à convertir »).
7. **Retour arrière** : dans le wiki, ouvrir l'historique d'une page puis restaurer la version « Avant la conversion », ou, pour tout le workspace, remettre la sauvegarde de l'étape 2 (`tar xzf ~/wiki-sauvegarde-….tgz -C ~/wiki`) avec l'ancien code ; le dépôt du workspace (`workspaces/<ws>/wiki/.git`) permet aussi `git -C workspaces/<ws>/wiki revert --no-edit HEAD` pour annuler la conversion.

En cas de problème : remettre la sauvegarde (`tar xzf ~/wiki-sauvegarde-….tgz -C ~/wiki`) et l'ancien code.

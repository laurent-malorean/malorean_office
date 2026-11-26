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

En cas de problème : remettre la sauvegarde (`tar xzf ~/wiki-sauvegarde-….tgz -C ~/wiki`) et l'ancien code.

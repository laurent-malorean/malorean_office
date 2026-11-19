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
- Les pages enfants sont affichées par ordre alphabétique de titre (remplacé à l'étape 24 : ordre des liens dans la page parente).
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

## Étapes suivantes *(validées, une capacité visible par étape)*

### Lecture : finir l'affichage

3. **Puces et listes numérotées**, imbricables (seuls blocs qui en contiennent d'autres). — *terminée*
   - Comme dans Notion, chaque élément de liste est un bloc.
   - La numérotation suit la position de l'élément ; le numéro de départ écrit dans le fichier est ignoré.
   - Un contenu non pris en charge à l'intérieur d'un élément de liste s'affiche en texte brut dans cet élément.
4. **Blocs simples à plat** : case à cocher (affichée, pas encore cliquable), citation, séparateur, bloc de code. — *terminée*
   - Une case à cocher s'écrit comme une puce commençant par « [ ] » ou « [x] ». Une case cochée est affichée barrée et grisée.
   - Une case à cocher ne contient pas d'autres blocs : si le fichier en imbrique sous elle, ils s'affichent juste après elle.
   - Une citation sur plusieurs paragraphes garde un paragraphe par ligne.
   - Le langage indiqué sur un bloc de code est ignoré.
5. **Callouts** au format Obsidian : type, couleur, icône, titre facultatif. — *terminée*
   - Les 13 types d'Obsidian et leurs alias sont reconnus, sans distinction de majuscules ; un type inconnu s'affiche comme une note.
   - Sans titre, le callout affiche le nom de son type en français (Note, Astuce, Avertissement…).
   - Le marqueur de repli d'Obsidian est ignoré : un callout n'est jamais replié.
6. **Mises en forme en ligne** : barré, code dans la ligne, liens externes. — *terminée*
   - Seuls les liens web (http, https) et mail sont des liens externes ; un lien d'un autre type s'affiche en texte simple (précaution de sécurité).
   - Un lien externe s'ouvre dans un nouvel onglet et porte une petite flèche.
   - Une image s'affiche par son texte alternatif ; une balise HTML dans le texte est ignorée et seul son texte reste.
7. **Liens vers une page du workspace** ; un lien vers une page absente s'affiche comme cassé. — *terminée*
   - Un lien vers une page est un lien Markdown ordinaire vers son fichier, écrit depuis l'emplacement de la page qui le contient (comme dans tout éditeur Markdown) ; une ancre éventuelle est ignorée.
   - Un lien qui sort du workspace n'est pas un lien.
   - Un lien cassé reste visible, grisé et barré, avec une explication au survol.
8. **Recherche** dans un workspace. — *terminée*
   - Sans distinction de majuscules ni d'accents ; une page n'est trouvée que si elle contient tous les mots cherchés (titre et contenu confondus).
   - Classement : les pages dont le titre contient tous les mots d'abord, puis par nombre d'occurrences ; 20 résultats au plus.
   - Chaque résultat montre un extrait autour du premier mot trouvé ; les mots sont surlignés.
   - Champ en haut de la barre latérale, accessible par ⌘K / Ctrl K ; Entrée ouvre le premier résultat, Échap efface.

### Écriture : ouvrir par le plus simple

9. **Modifier tout le Markdown d'une page** dans une zone de texte ; enregistrement refusé si le fichier a changé entre-temps. — *terminée*
   - Chaque page lue porte une empreinte de son état enregistré ; un enregistrement fait sur une empreinte périmée est refusé, que la modification concurrente vienne du wiki ou d'un éditeur extérieur.
   - En cas de refus, le texte saisi reste à l'écran ; on peut recharger la version enregistrée (après confirmation).
   - Le Markdown modifié est le corps de la page : l'en-tête du fichier (titre) est conservé tel quel.
   - Quitter la page avec des modifications non enregistrées demande confirmation.
   - L'écriture d'un fichier est atomique : jamais de fichier à moitié écrit.
10. **Modifier le titre d'une page** (le nom du fichier ne change pas). — *terminée*
    - Comme dans Notion, le titre se modifie sur place : Entrée ou clic ailleurs enregistre, Échap annule.
    - Un titre tient sur une ligne ; les espaces en trop sont retirés ; un titre vide est refusé.
    - La page garde son nom de fichier, donc sa place et les liens vers elle restent valables.
    - Seule la ligne du titre change dans l'en-tête du fichier ; le reste de l'en-tête est conservé.
11. **Créer un workspace** avec sa page principale. — *terminée*
    - Depuis le sélecteur de workspace : « Nouveau workspace », puis un nom.
    - Le nom saisi devient le titre de la page principale ; le nom du workspace et celui de sa page principale en sont tirés (minuscules, sans accents, mots séparés par des tirets).
    - Refus si un workspace porte déjà ce nom, majuscules, accents et ponctuation ignorés ; refus si le nom ne contient ni lettre ni chiffre.
    - À la première visite d'un workspace, sa page principale est dépliée dans la barre latérale.
12. **Édition par blocs**, comme dans Notion : modifier un bloc, insérer un bloc entre deux blocs, supprimer, monter, descendre. Coexiste avec la modification du Markdown entier. Le choix d'un front sans build y sera réexaminé. — *terminée*
    - Un clic sur un bloc l'ouvre sur place, en Markdown. Entrée enregistre et ouvre un nouveau bloc juste en dessous ; Maj+Entrée va à la ligne ; Échap annule ; quitter le bloc enregistre.
    - Dans une liste, Entrée continue la liste (même type de puce, case décochée) ; Entrée sur un élément vide sort de la liste.
    - Dans un bloc de code, Entrée va à la ligne ; Ctrl/⌘+Entrée enregistre.
    - Vider un bloc le supprime. Un bloc peut devenir plusieurs blocs si on y écrit plusieurs paragraphes.
    - Au survol, une poignée à gauche : « + » ajoute un bloc en dessous ; « ⋮⋮ » ouvre un menu (modifier, insérer au-dessus, monter, descendre, supprimer).
    - Un élément de liste se déplace et se supprime avec ses sous-éléments. Les sous-éléments d'une case à cocher sont des blocs à part.
    - Les cases à cocher se cochent d'un clic.
    - Cliquer sous le dernier bloc ajoute un bloc ; une page vide invite à écrire.
    - Le fichier est recomposé à chaque modification : les éléments d'une même liste restent collés, les listes numérotées sont renumérotées dans l'ordre.
    - Chaque modification est refusée si la page a changé entre-temps ; la page est alors rechargée.
    - Front sans build conservé : l'édition par blocs n'en a pas eu besoin.
13. **Créer une page enfant depuis un endroit de la page** : le lien vers la nouvelle page apparaît à cet endroit ; nom de fichier dérivé du titre ; refus si le nom existe déjà sous la même page. — *terminée*
    - Trois façons : « Nouvelle page en dessous » dans le menu d'un bloc ; taper « /page Titre » dans un nouveau bloc (comme dans Notion) ; « + Nouvelle page » en bas de page (le lien va alors à la fin).
    - La nouvelle page s'ouvre aussitôt, prête à être complétée.
    - Le lien est un paragraphe contenant seulement le lien vers la page.
    - Refus si une page voisine porte déjà ce nom (majuscules, accents et ponctuation ignorés) : rien n'est créé.
    - Si la page d'origine a changé entre-temps, la création est annulée : jamais de page sans lien.

### Suppression

14. **Corbeille** : suppression avec les enfants, liens qui ne mènent plus nulle part, restauration avec les enfants, rangement sous la page principale si le parent est encore dans la corbeille ; la page principale ne peut pas être supprimée. — *terminée*
    - Bouton corbeille en haut de la page (absent sur la page principale), avec confirmation indiquant le nombre de pages enfants emportées ; on revient ensuite sur la page parente.
    - Le lien vers une page supprimée reste dans le texte, affiché comme cassé ; il fonctionne de nouveau si la page est restaurée à sa place.
    - « Corbeille » en bas de la barre latérale : pages supprimées, la plus récente d'abord, avec date, nombre de pages enfants et ancien emplacement.
    - Une page restaurée sous la page principale (parent absent) change d'emplacement : les liens qui pointaient vers son ancien emplacement restent cassés.
    - Restauration refusée si une page porte déjà ce nom à l'endroit visé ; la page reste alors dans la corbeille.
    - Chaque workspace a sa propre corbeille, qui ne se vide pas.

### Compléments

15. **Menu « / » et bouton « + »**, comme dans Notion. — *terminée*
    - Taper « / » au début d'un bloc ouvre un menu : texte, page, titres 1 à 3, puce, liste numérotée, case à cocher, citation, callout, bloc de code, séparateur.
    - Le menu se filtre en tapant (sans tenir compte des accents) ; flèches pour choisir, Entrée ou Tab pour valider, Échap pour fermer le menu seulement.
    - Choisir un type de bloc met en place sa syntaxe Markdown dans le bloc ; le séparateur est inséré aussitôt ; « Page » demande un titre et crée la page enfant à cet endroit.
    - Le « + » de la poignée ouvre ce même menu : on y ajoute un bloc ou une page.
    - Un menu ouvert puis abandonné n'ajoute rien.
    - « /page Titre » puis Entrée crée directement la page.

16. **Glisser-déposer un bloc** avec la poignée ⋮⋮. — *terminée*
    - On glisse la poignée ⋮⋮ ; une ligne bleue montre où le bloc va atterrir. Un simple clic sur ⋮⋮ ouvre toujours le menu.
    - Un bloc peut maintenant se déplacer de plusieurs crans d'un coup ; un déplacement qui dépasse le bord s'arrête au bord.
    - Un élément de liste se déplace avec ses sous-éléments.

17. **Titres sur fond bleu**, sur toute la largeur de la page. — *terminée*
    - Le fond est plus soutenu pour les titres de niveau 1 et s'éclaircit jusqu'au niveau 5, pour lire la hiérarchie d'un coup d'œil ; il est adapté au mode sombre.

18. **Saisie confortable**, comme dans Notion. — *terminée*
    - Tab fait entrer un élément de liste d'un niveau, sous l'élément du dessus ; Maj+Tab le fait sortir d'un niveau. Ses sous-éléments le suivent. Sur la première ligne d'un bloc, Tab range l'élément sous l'élément de liste du bloc précédent.
    - Dans un bloc de code, Tab insère deux espaces.
    - ⌘B / Ctrl B met en gras, ⌘I / Ctrl I en italique (un second appui retire la mise en forme) ; ⌘K / Ctrl K fait de la sélection un lien, l'adresse étant prête à être tapée. Hors saisie d'un bloc, ⌘K reste la recherche.
    - « [[ » ou « @ » (en début de mot) suivis du début d'un titre proposent les pages du workspace, avec leur chemin ; le choix insère un lien vers la page, écrit correctement quel que soit l'endroit des deux pages. Une adresse mail ne déclenche pas la liste.
    - Le menu « / » propose chaque type de callout (Note, Astuce, Info, Succès, Question, Avertissement, Danger, Échec, Bug, Exemple, Citation, Résumé, À faire).
    - En bas de chaque page, « Pages qui pointent ici » liste les pages qui contiennent un lien vers elle (absente s'il n'y en a pas).

19. **Lignes vides**, comme dans Notion. — *terminée*
    - Entrée sur un bloc vide crée une ligne vide et ouvre un nouveau bloc en dessous.
    - Dans le fichier, une ligne vide s'écrit `&nbsp;` (espace insécable seul) : le Markdown ignore les lignes blanches, mais pas ce caractère. Obsidian l'affiche aussi comme une ligne vide.
    - Une ligne vide s'ouvre vide ; Retour arrière sur un bloc vide le supprime ; quitter une ligne vide sans rien taper la garde.
    - Un bloc vide qu'on quitte sans appuyer sur Entrée n'ajoute rien.

20. **Connexion** par identifiant et mot de passe. — *terminée*
    - Sans connexion, rien n'est accessible : un écran de connexion s'affiche, puis la page demandée s'ouvre.
    - Les comptes se créent en ligne de commande (`uv run wiki-compte ajouter <login>`, voir `docs/connexion.md`) ; le mot de passe n'est jamais stocké, seulement son empreinte.
    - Un compte voit tous les workspaces. Une connexion dure 12 heures ; « Se déconnecter » en bas de la barre latérale.
    - Après 5 essais ratés depuis une même adresse, ou 10 sur un même compte, les essais sont refusés pendant 5 minutes.
    - Connexion par Google : abandonnée.

21. **ChatGPT** : un GPT personnalisé lit et écrit dans le wiki. — *terminée*
    - Pas de MCP : avec l'offre ChatGPT Plus, un connecteur MCP ne peut que lire ; les Actions d'un GPT personnalisé, elles, peuvent écrire.
    - Accès par clé d'API (`uv run wiki-cle creer chatgpt`), révocable ; mode d'emploi complet dans `docs/chatgpt.md` (clé, tunnel Tailscale Funnel, création du GPT).
    - Sept opérations : lister les workspaces, chercher partout, arborescence, lire, créer une page (avec contenu), ajouter à la fin d'une page, remplacer une page (avec contrôle de version).
    - Les écritures peuvent être « toujours autorisées » dans ChatGPT.

22. **Callouts sur plusieurs lignes** — *terminée*
    - Chaque ligne écrite dans un callout reste une ligne à l'affichage, comme dans Obsidian.
    - Maj+Entrée dans un callout ou une citation ajoute une ligne au même bloc.

23. **Une clé d'API = un workspace** — *terminée*
    - Une clé est créée pour un workspace précis, qui doit exister : `uv run wiki-cle creer <nom> --workspace <ws>`.
    - La clé ne voit que son workspace : les autres sont « introuvables » (on ne révèle pas qu'ils existent) ; elle ne peut pas créer de workspace.
    - Pour ChatGPT, le workspace devient facultatif : par défaut, celui de la clé. Un GPT = une clé = un workspace.
    - Le workspace est rangé avec l'empreinte de la clé, dans le même fichier secret, hors de git.
    - Les personnes connectées voient toujours tous les workspaces. Les anciennes clés sans workspace sont refusées : à recréer.

24. **Ordre des pages enfants** — *terminée*
    - Les pages enfants (barre latérale, bas de page, menus du fil d'Ariane) suivent l'ordre de leurs liens dans la page parente.
    - Celles qui n'ont pas de lien dans la page parente viennent ensuite, par ordre alphabétique.

25. **Pages et blocs mêlés, sans séparation** — *terminée*
    - Plus de liste « Pages » en bas de page : une page enfant est un bloc comme un autre, à l'endroit de son lien, déplaçable parmi les paragraphes, callouts, etc.
    - Une page enfant sans lien dans sa page parente (fichier ajouté à la main) s'affiche de la même façon, à la fin de la page.
    - Les pages d'exemple reçoivent les liens qui leur manquaient.
    - Plus de bouton « + Nouvelle page » en bas : une page se crée comme un bloc (« + », « / », menu du bloc).

26. **Callouts identiques à Obsidian** — *terminée*
    - Une page ouverte dans Obsidian doit avoir le même rendu : les 13 types et leurs synonymes sont ceux d'Obsidian.
    - Titre par défaut : le type tel qu'écrit, avec une majuscule (« error » → « Error »), comme Obsidian.
    - Icônes d'Obsidian (bibliothèque Lucide), couleurs du thème par défaut d'Obsidian en clair et en sombre (valeurs de sa documentation), mêmes dimensions (pas de bordure, coins arrondis, marge intérieure).
    - Repliable : `+` (déplié) ou `-` (replié) après le type ; cliquer sur le titre replie ou déplie.
    - Contenu riche : un callout contient tous les types de blocs, y compris d'autres callouts.

27. **Serveur MCP, pour un plugin ChatGPT** — *terminée*
    - OpenAI retire les GPT personnalisés le 11 décembre 2026 et les remplace par des plugins ; les actions d'un GPT ne passent pas dans le plugin. Le wiki offre donc un serveur MCP, que le plugin appelle.
    - Mêmes opérations que pour le GPT : chercher, arborescence, lire, créer une page, ajouter à une page, remplacer une page (refusé si la page a changé). Les consignes d'utilisation sont envoyées par le wiki.
    - Même clé d'API, même cloisonnement : une clé ne voit que son workspace. La clé se donne dans l'en-tête, ou dans l'adresse pour une IA qui ne sait pas envoyer d'en-tête (cas de ChatGPT sans OAuth).
    - Fonctionne aussi avec d'autres IA compatibles MCP (Claude…).
    - Les routes du GPT restent en place jusqu'à la disparition des GPT.

28. **Avant la mise en ligne : sessions révocables** — *terminée*
    - Se déconnecter ferme la session côté serveur : une copie du cookie ne marche plus.
    - Supprimer un compte ou changer son mot de passe ferme toutes ses sessions aussitôt.
    - Les sessions ouvertes avant cette version sont refusées : il faut se reconnecter une fois.

29. **Avant la mise en ligne : création de page en une étape** — *terminée*
    - Une page créée par ChatGPT ou par MCP avec son contenu est écrite en une seule fois : plus de page vide si la deuxième étape échouait.
    - Si la page parente a changé entre-temps, rien n'est créé.

30. **Avant la mise en ligne : clé MCP masquée dans les journaux** — *terminée*
    - La clé d'API donnée dans l'adresse du serveur MCP est remplacée par `•••` dans le journal des requêtes du wiki.

31. **Propriétés des pages, comme dans Obsidian** — *terminée*
    - Une page porte des propriétés (nom → valeur), enregistrées dans l'en-tête du fichier avec la syntaxe d'Obsidian.
    - Dans cette version, seules les propriétés texte se créent, se modifient et se suppriment ; les autres (listes, dates…) s'affichent et sont conservées.
    - Le titre n'est pas une propriété : il se modifie comme titre.
    - Bloc « Propriétés » repliable sous le titre ; une adresse internet est un lien.
    - ChatGPT et MCP lisent et écrivent les propriétés ; ils indiquent la source d'un contenu venu d'internet.
    - Documentation MCP à part (`docs/mcp.md`), à tenir à jour à chaque évolution (`directive.md`).

32. **Pièces jointes** — *terminée*
    - « Pièce jointe » dans le menu « / » et le « + » : le fichier choisi est rangé avec la page, et un bloc apparaît à cet endroit ; un clic ouvre le fichier. Pas d'aperçu pour l'instant.
    - Lien Markdown ordinaire : s'ouvre aussi dans Obsidian. Nom déjà pris → « rapport 1.pdf ».
    - 200 Mo par fichier (réglable : `WIKI_MAX_ATTACHMENT_MB`), reçus au fil de l'eau.
    - Fichiers réservés aux connectés et ouverts sans rien pouvoir exécuter. Supprimer le bloc garde le fichier.
    - Pas d'accès des IA aux pièces jointes dans cette version.

33. **Importer un PDF depuis son adresse** — *terminée*
    - « /pdf » dans l'interface, `importPdf` (ChatGPT), `import_pdf` (MCP), route de l'API : adresse + titre → page « source, Raw, Transcript ».
    - Page créée tout de suite, transcription en arrière-plan (une à la fois) ; la page se met à jour d'elle-même.
    - Seulement les PDF ; adresses du réseau local refusées ; titre vérifié avant le téléchargement.
    - pymupdf4llm : mode léger par défaut (mesuré ~200 Mo), modèle de mise en page en option (~500 Mo, risqué sur un Pi 3 : à mesurer sur la machine). Pas d'OCR.
    - Prochaine étape : la page web (trafilatura).

34. **Importer une page web depuis son adresse** — *terminée*
    - `import_page` (API, ChatGPT, MCP) : page créée avec sa source ; contenu principal sous « Transcript » s'il est récupérable ; réponse `content_imported` + `reason`.
    - `set_transcript` : transcript fourni par l'IA en dernier recours ; propriété `transcript: ia` (ou `wiki`).
    - Une adresse de PDF est importée comme un PDF.
    - Mesures : Raspberry Pi 3 ~0,4 s par page et ~80 Mo (10 pages de malorean.net) ; navigateur sans écran sur le Pi 3 : abandon après 3 min (Mac : 2,4 s). Les pages en JavaScript sont donc signalées, pas rendues.

35. **Mise à jour en direct** — *terminée*
    - Une page ouverte se met à jour quand elle change ailleurs (IA, Obsidian, à la main, autre onglet) ; pendant une saisie, un bandeau propose de recharger.
    - Le serveur prévient les navigateurs (server-sent events) ; les changements de fichiers sont signalés par le système (watchfiles), sans relecture en boucle.
    - Connexion ouverte seulement quand l'onglet est visible (limite de 6 connexions par site en http).

36. **Historique des pages (git)** — *terminée*
    - Un dépôt git par workspace ; une version après chaque modification (après 3 s de calme), signée : personne, clé d'API, ou « hors du wiki ».
    - Bouton « Historique » : liste des versions, lecture d'une ancienne version, restauration (une nouvelle version : rien n'est perdu).
    - Pas d'historique pour un workspace déjà dans un autre dépôt git (workspaces d'exemple du dépôt du code).
    - En attendant, sur malorean : sauvegarde par cron toutes les 5 minutes (même dépôt, repris par le wiki).

37. **Déplacer une page** — *terminée*
    - Bouton « Déplacer… » (choix de la page de destination avec recherche) ; `move_page` pour MCP, `movePage` pour ChatGPT.
    - La page part avec ses sous-pages et pièces jointes ; son bloc passe de l'ancienne page parente à la fin de la nouvelle ; les liens du workspace sont corrigés.

38. **Pages en JavaScript : import par un navigateur (option)** — *terminée*
    - `WIKI_IMPORT_NAVIGATEUR=1` dans `.env` : une page web sans texte est affichée dans un navigateur sans écran (Playwright, Chromium), puis son texte extrait. Désactivé par défaut : comportement inchangé.
    - Aucune requête de la page n'atteint le réseau local (redirections comprises).
    - Mesures (Mac) : stockage ~350 Mo (bibliothèque 145 Mo, navigateur 203 Mo) ; mémoire 436 à 625 Mo pendant l'import, 0 sinon ; excalidraw.com : 0 mot sans navigateur, 86 avec.

39. **Liens écrits par ChatGPT** — *terminée*
    - Constat : ChatGPT écrivait les liens avec le chemin de la page dans l'API (`accueil/livre2/texte.md`) au lieu du lien relatif (`livre2/texte.md`) : liens cassés, sous-pages affichées en bas.
    - Le wiki corrige ces liens à l'écriture (`create_page`, `append_to_page`, `replace_page`) et signale les liens vers des pages absentes.
    - `create_page` range le lien sous un titre de la page parente (`section`).
    - `read_page` signale liens à corriger, liens cassés, sous-pages sans lien.

40. **ChatGPT : modifier sans tout réécrire** — *terminée*
    - Constat : un remplacement de la page Accueil par ChatGPT avait effacé l'introduction, des encadrés et le lien d'une sous-page.
    - `replace_section` : modifier une seule section ; `append_to_page` sous un titre.
    - `replace_page` et `replace_section` disent les blocs disparus et les sous-pages qui ne sont plus liées.
    - `rename_page`, `delete_page` (corbeille ; confirmation demandée dans ChatGPT pour le GPT), `restore_page`.

41. **Une clé d'API, plusieurs workspaces** — *terminée*
    - Une clé donne accès à une liste de workspaces ; le premier sert par défaut ; les autres workspaces restent introuvables.
    - `wiki-cle creer <nom> --workspace a --workspace b` ; `wiki-cle workspaces <nom> a b c` change la liste sans changer la clé.
    - MCP `list_workspaces` ; recherche sans workspace dans tous ceux de la clé.

42. **Corbeille : suppression définitive** — *terminée*
    - Bouton « Supprimer » par page, cases à cocher et « Tout sélectionner » pour supprimer en masse ; fenêtre de confirmation.
    - Seulement depuis le wiki : refusé aux clés d'API, aucun outil MCP.

43. **Un dossier par outil dans chaque workspace** — *terminée*
    - Le wiki d'un workspace est dans `workspaces/<ws>/wiki/` (pages, pièces jointes, corbeille, historique git) ; d'autres outils viendront à côté, chacun avec son historique.
    - Migration faite par le wiki au démarrage ; vérifiée sur les données réelles (LDE-CONTEXT, anglais, scrapy : pages, versions et corbeille identiques).

44. **Cartes mentales** — *terminée (première version)*
    - Un type de page du wiki (et non un outil à part, comme d'abord essayé) : « /mindmapping » crée une carte sous la page.
    - Éditeur : racines au double-clic, Tab/Entrée/Suppr, renommer, glisser un nœud vers un autre parent ou en racine, déplacer la vue, zoom.
    - Format : liste à puces + place des racines dans l'en-tête ; ChatGPT sait qu'une page est une carte.
    - Plus tard : replier une branche, liens vers des pages dans un nœud, annuler, couleurs, export en image, outils MCP dédiés.
    - IA : outils dédiés (MCP et API du GPT) pour lire, créer et modifier une carte nœud par nœud ; la place des racines est protégée.
    - Puis : réordonner les frères (bords haut et bas d'un nœud), titres mis en forme avec liens, mise à jour en direct (changement refait sur la nouvelle version en cas de conflit), Ctrl+Z, replier une branche (retenu dans le navigateur), export PNG.

45. **Kanban** — *terminée (interface)*
    - Type de page « /kanban », comme Trello : colonnes, cartes glissées, carte ouverte avec description en haut, checklists (une ou plusieurs), commentaires signés, couleur.
    - Un seul fichier Markdown lisible (option retenue) ; ni échéances ni étiquettes.


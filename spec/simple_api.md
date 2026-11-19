# API — liste simple

## Connexion

- Se connecter
  - Ouvrir une session avec un identifiant et un mot de passe ; sans session, rien n'est accessible.
- Se déconnecter
  - Fermer la session.
- Session en cours
  - Savoir qui est connecté.

## Lire

- Lister les workspaces
  - Connaître tous les workspaces disponibles et la page principale de chacun.
- Consulter un workspace
  - Connaître un workspace précis et sa page principale, pour y entrer.
- Arborescence d'un workspace
  - Obtenir toutes les pages d'un workspace rangées les unes sous les autres, pour naviguer.
- Consulter une page
  - Lire une page : son titre, ses blocs (et le Markdown de chacun), son fil d'Ariane, ses pages enfants, et savoir quels liens sont cassés.
- Rechercher
  - Trouver les pages d'un workspace qui contiennent tous les mots cherchés, avec un extrait.
- Lire le Markdown d'une page
  - Obtenir tout le Markdown d'une page et sa version, pour le modifier d'un coup.

## Écrire

- Enregistrer le Markdown d'une page
  - Remplacer tout le contenu d'une page, refusé si elle a changé entre-temps.
- Modifier un bloc
  - Insérer un bloc entre deux blocs, remplacer, supprimer, monter ou descendre un bloc.
- Renommer une page
  - Changer le titre d'une page sans changer sa place.
- Changer une propriété
  - Ajouter, modifier ou retirer une propriété texte d'une page (comme dans Obsidian), refusé si la page a changé entre-temps.
- Joindre un fichier
  - Ranger un fichier avec la page et insérer son bloc à un endroit de la page.
- Importer un PDF depuis son adresse
  - Créer, à un endroit de la page, une page « source, Raw, Transcript » : le PDF joint et son texte en Markdown (transcrit en arrière-plan).
- Ouvrir une pièce jointe
  - Obtenir le fichier, sans qu'il puisse rien exécuter dans le wiki.
- Créer une page enfant
  - Créer une page à un endroit d'une page ; son lien y apparaît.
- Créer un workspace
  - Créer un workspace et sa page principale.

## Corbeille

- Supprimer une page
  - Envoyer une page et ses pages enfants dans la corbeille.
- Consulter la corbeille
  - Lister les pages supprimées d'un workspace.
- Restaurer une page
  - Remettre une page et ses enfants à leur place, ou sous la page principale.

## Pour une IA, par MCP (plugin ChatGPT, Claude…)

Les mêmes opérations que pour le GPT ci-dessous, sauf la liste des workspaces : chercher, arborescence, lire une page, créer une page, ajouter à une page, remplacer une page, changer une propriété. Détail : `docs/mcp.md`. Une clé d'API ne donne accès qu'à un workspace. La clé se donne dans l'en-tête ou dans l'adresse du serveur.

## Pour ChatGPT (GPT personnalisé, jusqu'au 11 décembre 2026)

Une clé d'API donne accès à un ou plusieurs workspaces ; sans précision, le premier est utilisé.

- Lister les workspaces
  - Connaître les workspaces de la clé et le titre de leur page principale.
- Chercher
  - Trouver des pages dans un workspace, ou dans tous ceux de la clé, avec un extrait.
- Arborescence
  - Voir toutes les pages d'un workspace et leur niveau.
- Lire une page
  - Obtenir son Markdown, son chemin, ses pages enfants et ses propriétés.
- Créer une page
  - Créer une page sous une autre, avec son contenu et ses propriétés (dont sa source) ; le lien s'ajoute à la fin de la page parente.
- Ajouter à une page
  - Ajouter du contenu à la fin d'une page.
- Remplacer une page
  - Réécrire tout le contenu, refusé si la page a changé depuis sa lecture.
- Changer une propriété
  - Ajouter, modifier ou retirer une propriété texte d'une page, par exemple sa source.
- Importer un PDF
  - Créer une page « source, Raw, Transcript » à partir de l'adresse d'un PDF.
- Importer une page
  - Créer une page à partir d'une adresse (page web ou PDF), avec son contenu s'il est récupérable ; dire sinon pourquoi.
- Donner un transcript
  - Quand le wiki n'a pas pu récupérer une page : y mettre le texte lu par l'IA (marqué comme tel).

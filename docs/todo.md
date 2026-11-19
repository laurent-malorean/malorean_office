## Archi

- [x] Migration au démarrage - Un fichier posé à la racine d'un workspace fait disparaître tout son contenu du wiki. Ne migrer que si l'ancien rangement est réellement présent.
- [x] Enregistrement des cartes mentales et Kanban - Après une erreur réseau, plus rien n'est enregistré, sans message pour la carte mentale. Signaler l'erreur et continuer à enregistrer les modifications suivantes.
- [x] Commentaires Kanban - L'auteur et la date viennent du navigateur : n'importe qui peut signer au nom d'un autre. Le serveur les fixe et refuse de modifier le commentaire d'autrui.
- [x] Modifications simultanées - Quand une IA ou Obsidian modifie la même page, la saisie en cours est perdue. Une seule règle partout : rejouer la modification, sinon garder le brouillon.
- [x] Arborescence - Toutes les branches déjà ouvertes sont redemandées à chaque navigation, et la requête grossit sans limite. Ne charger que la branche dépliée, et paginer les longues listes de sous-pages.
- [x] Tenue à 10 000 pages - Recherche, pages qui pointent ici, choix d'une page et déplacement prennent environ 2,5 s (mesuré sur Mac, tests de charge). Le wiki ne garde que 5 000 résumés de pages : au-delà, il relit tout.
- [x] Supprimer le GPT ChatGPT - Chaque action IA est écrite deux fois, pour le GPT et pour le serveur MCP. Seul le serveur MCP est utilisé : supprimer le GPT et sa documentation dès maintenant.
- [x] Découpage du serveur - Ajouter un type de page ou un outil touche une dizaine d'endroits. Découper le stockage et les routes en morceaux plus petits, avec un registre des types de page.
- [x] Tests de l'interface - La logique de l'interface ne se teste que dans un navigateur. Ajouter des tests sans navigateur, puis découper les trois très grosses fonctions (carte mentale, éditeur de blocs, Kanban).
- [x] Documentation et contrôles automatiques - La documentation d'architecture contredit le code (elle dit qu'il n'y a aucun cache). La tenir à jour à chaque évolution, et lancer les tests automatiquement à chaque commit.

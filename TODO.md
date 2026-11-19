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
- [ ] Kanban : outils pour ChatGPT (lire, ajouter et déplacer des cartes, cocher, commenter)
- [ ] Cartes mentales : branches des deux côtés de la racine, recherche dans la carte, flèches du clavier, boutons + enfant / + frère sur écran tactile, liste ↔ carte
- [ ] Sauvegarde hors du Pi (envoi du dépôt git ailleurs)

## Finitions

- [x] Mettre à jour le Manuel complet (ce qui est pris en charge)
- [x] Mettre à jour la liste simple des API
- [x] Mettre à jour les specs techniques

## Plus tard

- [ ] Mise en ligne : Tailscale Funnel + `.env` (WIKI_PUBLIC_URL, WIKI_SECURE_COOKIES) — voir docs/chatgpt.md

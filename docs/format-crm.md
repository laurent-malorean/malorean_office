# Format des fichiers d'un CRM

Le contrat commun à tous les logiciels qui lisent et écrivent un CRM en Markdown. Un dossier de CRM copié d'un logiciel à l'autre doit marcher sans conversion : même rangement, mêmes propriétés, mêmes règles d'écriture. Ce document se lit seul.

Le dossier d'exemple qui l'accompagne (`crm-iso/` : `clients.md` et son dossier `clients/`) est au format décrit ici. Il sert de test aux deux côtés : on le charge, on le réécrit sans rien changer, et le fichier ne doit pas bouger d'un octet (§ 9).

## 1. Principes

- Un CRM est une note ; ses fiches aussi. Un fichier par fiche, en Markdown ordinaire, lisible et modifiable à la main (Obsidian, un éditeur, une IA).
- Chaque information n'est écrite qu'à un endroit : les listes affichées (actions d'une personne, personnes d'une entreprise, colonnes du Kanban, compteurs) sont calculées, jamais recopiées.
- Rien de ce qu'une personne a écrit dans un fichier n'est perdu quand le logiciel enregistre (§ 9).
- Une fiche rendue illisible par une main extérieure (statut inconnu, valeur incompréhensible) est laissée de côté, jamais effacée.
- Un logiciel peut ignorer ce qu'il ne connaît pas : une propriété inconnue est gardée telle quelle.

## 2. Rangement

Un CRM est un fichier ; ses fiches sont dans un dossier qui porte son nom, un dossier par sorte de fiche. Un dossier naît avec sa première fiche. Il n'y a **pas** de fichier pour un dossier de fiches (`entreprises.md`, `actions.md`… n'existent pas).

```
clients.md                                      type: crm
clients/projets/refonte-du-site.md              type: crm-projet
clients/entreprises/acme.md                     type: crm-entreprise
clients/personnes/jean-dupont.md                type: crm-personne
clients/actions/2026-11-24-demande-de-devis.md  type: crm-action
```

- Une note est un CRM quand la première propriété `type:` de son en-tête, au premier niveau, vaut `crm`. Ses fiches sont celles du dossier du même nom (même dossier parent, nom sans `.md`).
- Le nom de fichier d'une entreprise, d'une personne ou d'un projet est son nom en kebab-case (minuscules, sans accents, mots séparés par `-`), suivi de `-2`, `-3`… s'il est pris. Celui d'une action est la date de sa création et son titre en kebab-case, suivis d'un numéro si le nom est pris.
- **Renommer une fiche change son titre, jamais son nom de fichier** : les autres fiches la désignent par ce nom.
- Une fiche désigne une autre fiche par `[[nom-de-fichier]]`, sans dossier ni extension. Une référence à une fiche qui n'existe plus est ignorée à l'affichage, puis retirée au prochain enregistrement de la fiche qui la porte.
- Renommer le CRM change son titre, son nom de fichier **et** le nom de son dossier de fiches (`clients.md` + `clients/` deviennent `prospects.md` + `prospects/`) ; les fiches ne sont pas réécrites.

## 3. Le titre et le texte d'une fiche

Pour le CRM comme pour chaque fiche :

- Le **titre** est le premier titre `# ` du texte, hors en-tête et hors bloc de code. Il n'y a **pas** de propriété `title`.
- Le **texte** de la fiche est tout ce qui suit la ligne du titre. Selon la fiche, ce sont les notes libres (entreprise, personne), la description et ses parties (action) ou un texte gardé tel quel (projet, CRM).
- Une fiche sans titre `#` s'affiche sous son nom de fichier.

## 4. Les fiches

### 4.1 Le CRM

```markdown
---
type: crm
etapes: [Progress, WaitingFor]
tags: [exemple]
---
# Clients
```

- `etapes` : la liste ordonnée des étapes (liste YAML). Absente : « Progress » puis « WaitingFor ». Une liste vide `[]` : aucune étape (le Kanban n'a que TODO, Done et Cancel). Elle se change dans le logiciel, pas à la main.
- `tags` : voir § 7.
- Le texte sous le titre n'est jamais modifié par le logiciel, ni montré.

### 4.2 Une entreprise

```markdown
---
type: crm-entreprise
site: https://acme.fr
secteur: Industrie
adresse: 12 rue des Lilas, Lyon
telephone: 01 23 45 67 89
tags: [client]
---
# Acme

Notes libres sur l'entreprise, en Markdown.
```

Seul le titre est obligatoire ; les autres propriétés sont facultatives. Le texte sous le titre est les notes libres.

### 4.3 Une personne

```markdown
---
type: crm-personne
fonction: Responsable maintenance
entreprise: '[[acme]]'
parcours: ['[[globex]] · 2024-01-10 → 2026-03-01', '[[acme]] · 2026-03-01 →']
email: jean.dupont@acme.fr
telephone: 06 12 34 56 78
linkedin: https://www.linkedin.com/in/jean-dupont
tags: [décideur]
---
# Jean Dupont

Notes libres sur la personne.
```

- Le titre est le nom entier (prénom et nom), obligatoire.
- Une personne sans entreprise n'a pas de propriété `entreprise` : elle est dans **NODATA** (l'absence d'entreprise ; ce n'est pas une fiche).
- `parcours` : une ligne par passage, `[[entreprise]] · début → fin` (jour au format `2026-03-01`), la fin vide pour le passage en cours.
- L'entreprise et le parcours se changent par « Changer d'entreprise » dans le logiciel, pas à la main.

### 4.4 Une action

```markdown
---
type: crm-action
personnes: ['[[jean-dupont]] · [[acme]]', '[[marie-durand]]']
statut: Progress
date: '2026-11-24'
canal: e-mail
projet: '[[refonte-du-site]]'
couleur: violet
tags: [urgent, salon]
notes: ['[[Cahier des charges]]']
rang: 2
---
# Demande de devis

Pour 3 postes. Voir le [[plan de la salle]].

#### Liste à cocher : Préparation
- [x] Relire la demande
- [ ] Chiffrer

#### Commentaires
- 2026-11-24 10:32 · Rappelé, pas de réponse.
  Retenter jeudi.
```

- **Titre** : une ligne, obligatoire.
- **`personnes`** : zéro, une ou plusieurs personnes, sans doublon (liste YAML). Chaque entrée est `[[personne]]`, suivie de ` · [[entreprise]]` : l'entreprise de la personne **au moment** où elle a été donnée à l'action. Sans ` · …`, la personne était dans NODATA. Propriété absente : aucune personne. Une action passée reste ainsi attachée à l'ancienne entreprise quand la personne en change.
- **`statut`** : le nom de la colonne (§ 6). Lu sans compter majuscules ni accents ; écrit comme la colonne.
- **`date`** : au format `2026-11-24`. Pour une action ouverte, le jour où elle est à faire ; pour une action terminée, celui où elle a été faite.
- **`canal`** : l'un de `appel`, `e-mail`, `rendez-vous`, `courrier`, `salon`, `réseau social`, `autre` ; absent ou autre valeur : aucun.
- **`projet`** : `[[projet]]`, un seul ; absent : « Sans projet ».
- **`couleur`** : un nom de la palette (§ 8) ; absent ou autre nom : sans couleur (un nom inconnu disparaît au prochain enregistrement).
- **`tags`** : voir § 7.
- **`notes`** : les notes liées, `[[titre de la note]]` (liste YAML), comme un lien entre notes : l'action renvoie à des notes ordinaires (hors CRM).
- **`rang`** : un entier ≥ 1, la place choisie à la main dans la colonne ; absent : pas de place choisie.
- **Description** : le texte sous le titre, hors listes à cocher et commentaires. Tout le Markdown, liens entre notes compris.
- **Liste à cocher** : une ligne `#### Liste à cocher : nom`, puis une ligne `- [ ]` ou `- [x]` par élément.
- **Commentaires** : une ligne `#### Commentaires`, puis `- AAAA-MM-JJ HH:MM · texte` par commentaire (heure locale de l'ordinateur) ; les lignes suivantes d'un commentaire sont en retrait de deux espaces. Un commentaire n'a pas d'auteur.
- La description, les listes à cocher et les commentaires peuvent se suivre **dans n'importe quel ordre** : une partie va de son titre `####` jusqu'au titre `####` d'une autre partie, ou jusqu'à la fin. Le logiciel les écrit dans l'ordre : description, listes à cocher, commentaires.
- Une ligne d'une partie qui n'a pas sa place (texte dans une liste à cocher, ligne d'un commentaire qui ne commence pas par `- date · ` et n'est pas en retrait) est gardée dans la description, à sa fin.

### 4.5 Un projet

```markdown
---
type: crm-projet
couleur: bleu
tags: [prioritaire]
---
# Refonte du site
```

- Une couleur absente ou inconnue se lit comme la première couleur de la palette, sans modifier le fichier ; une couleur n'est écrite que si on en choisit une.
- Le texte sous le titre est gardé tel quel, jamais montré.

## 5. Noms et unicité

- Dans un CRM, deux entreprises, deux personnes ou deux projets ne portent pas le même nom : deux noms sont les mêmes quand ils sont égaux sans majuscules, sans accents et sans ponctuation. Le nom est refusé avec un message.
- Un **e-mail déjà connu** d'une autre personne du CRM est signalé à la saisie (risque de doublon), sans bloquer.
- Plusieurs actions peuvent porter le même titre.

## 6. Statuts et étapes

- Statuts fixes : « TODO » (première colonne), « Done » et « Cancel » (dernières). Entre eux, les étapes du CRM dans leur ordre.
- Une action est **ouverte** si elle est « TODO » ou dans une étape ; **terminée** si elle est « Done » ou « Cancel ».
- On passe librement d'un statut à n'importe quel autre.
- Une action dont le statut n'est pas une colonne du CRM (fichier écrit à la main, étape retirée entre-temps) reste visible, rangée dans « TODO », sans que son fichier change.
- Une étape : ne porte ni le nom d'une colonne fixe, ni celui d'une autre étape (sans compter majuscules ni accents) ; tient sur une ligne et fait 40 caractères au plus. Renommée, elle garde ses actions et leur rang ; retirée, elle renvoie ses actions en « TODO » (leur rang s'efface).
- **Retard** : une action ouverte est en retard à partir du jour qui suit sa date. Une action terminée n'est jamais en retard.
- **Rang** : quand le statut d'une action change, sa propriété `rang` est retirée.

## 7. Étiquettes (`tags`)

- Le CRM, une entreprise, une personne, une action et un projet peuvent porter `tags` : une liste YAML (`tags: [urgent, salon]`). Écrite **seulement** s'il y a au moins une étiquette.
- Sans doublon, la casse ne compte pas (la première écriture est gardée) ; une étiquette est un mot court, sur une ligne, sans virgule ni chevron.
- Lue aussi : une chaîne à virgules (`tags: urgent, salon`) ou une liste à tirets. Écrite : toujours la liste entre crochets.
- La couleur d'une étiquette est tirée de son nom, la même partout : la somme des codes Unicode de son nom en minuscules, modulo 10, donne le rang dans la palette (0 = rouge).

## 8. Palette des couleurs

Les noms valent dans les fichiers et à l'écran ; l'ordre est celui des menus.

- rouge `#dc2626`, orange `#f97316`, jaune `#e3c400`, vert `#22a447`, turquoise `#14b8b0`, bleu `#2563eb`, violet `#9333ea`, rose `#ec6aa8`, marron `#92643a`, ardoise `#64748b`.

## 9. Ce que le logiciel change en enregistrant

- **Un geste ne change que le champ touché**, dans la version la plus récente du fichier : les autres propriétés, le texte inconnu et les propriétés libres (`aliases`, épinglage…) restent identiques **octet pour octet**.
- Pour une action, le logiciel réécrit seulement la partie touchée (description, une liste à cocher, les commentaires) ; l'ordre des parties est remis dans l'ordre du § 4.4 au premier enregistrement.
- Une propriété n'est écrite que si elle a une valeur ; une propriété vide est retirée.
- Le fichier finit par un seul retour à la ligne.
- Une action dont `rang` n'a plus de sens (statut changé) perd cette propriété.
- Un geste qui change plusieurs fichiers (supprimer une entreprise, une personne ou un projet ; changer les étapes) les écrit tous ensemble, ou aucun : interrompu, il est terminé au lancement suivant.
- Supprimer une entreprise : ses personnes passent à NODATA (leur parcours garde l'ancienne entreprise, fermée ce jour-là) ; les actions gardent l'entreprise du moment. Supprimer une personne : elle est retirée de la liste des personnes de chacune de ses actions ; les actions restent. Supprimer un projet : ses actions passent à « Sans projet ».

## 10. Test de conformité

Chaque logiciel doit passer le même contrôle sur le dossier d'exemple : charger le CRM, puis écrire chaque fiche sans rien changer ; le fichier doit rester **identique octet pour octet**. Puis, pour un geste qui change un seul champ, seul ce champ change dans le fichier.

## 11. Décisions de compatibilité

- Le titre d'une fiche écrite par un logiciel plus ancien dans une propriété `title:` reste lu ; l'écriture ne produit que le titre `#` (le premier enregistrement de la fiche la convertit).
- Les anciennes écritures restent lues et ne sont plus écrites : `tags` et `etapes` en chaîne à virgules, `#### Checklist : nom` pour une liste à cocher, un commentaire `- **auteur** · date · texte` (l'auteur est ignoré).
- Les propriétés `sens`, `auteur` et `entreprise` d'une action, d'un ancien format, sont ignorées à la lecture et **gardées telles quelles** dans le fichier (un geste ne les réécrit pas, comme toute propriété inconnue) ; une propriété `personne` (au singulier) se lit comme `personnes` à une entrée (avec l'entreprise de l'action), et se remplace par `personnes` au prochain enregistrement. Elles ne veulent rien dire dans ce format.
- Un logiciel qui a écrit des fichiers à l'ancien format peut les convertir d'un coup (au lieu de fiche par fiche, à chaque écriture) : la conversion applique exactement les règles ci-dessus, ne touche ni aux pages ordinaires ni aux propriétés inconnues, et garde `sens`, `auteur` et `entreprise` d'une action dans le fichier, sans effet : un dossier converti ne diffère du dossier d'exemple que par ces propriétés en plus. Les pages de dossier (`entreprises.md`…) d'un ancien CRM peuvent rester : elles ne veulent rien dire dans ce format.

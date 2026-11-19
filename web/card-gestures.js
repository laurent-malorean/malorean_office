// Les gestes sur les tags, les checklists et les commentaires d'une carte de Kanban ou d'une action du CRM : chacun change la carte
// (le modèle, kanban-board.js), puis la fait enregistrer ou redessiner. Les deux écrans ne diffèrent que par ce qui suit un
// changement (`apply`) : le Kanban enregistre le tableau, la fenêtre d'une action se redessine.

import { dateTime } from "./dates.js";
import * as model from "./kanban-board.js";

// target() : la carte ou l'action ; apply(changement, options) : applique le changement (il n'est pas enregistré s'il rend
// false : un commentaire vide) puis enregistre ou redessine, la carte étant relue avec { reload: true } ; setEditing(ce qu'on
// saisit) ; login() : la personne connectée.
export function cardGestures({ target, apply, setEditing, login }) {
  return {
    addTag: (name) => apply(() => model.addTag(target(), name) && (setEditing("tag"), true)), // le champ reste ouvert : le tag suivant
    removeTag: (name) => apply(() => model.removeTag(target(), name)),
    addChecklist: (name) => apply(() => (model.addChecklist(target(), name), setEditing(null))),
    renameChecklist: (k, name) => apply(() => (model.renameChecklist(target(), k, name), setEditing(null))),
    deleteChecklist: (k) => apply(() => model.deleteChecklist(target(), k)),
    addItem: (k, text) => apply(() => model.addItem(target(), k, text)),
    setDone: (k, n, done) => apply(() => model.setDone(target(), k, n, done)),
    deleteItem: (k, n) => apply(() => model.deleteItem(target(), k, n)),
    comment: (text) => apply(() => model.addComment(target(), login(), dateTime(), text), { reload: true }), // le wiki le signe à nouveau
    editComment: (n, text) => apply(() => model.editComment(target(), n, text) && (setEditing(null), true)),
    deleteComment: (n) => apply(() => model.deleteComment(target(), n)),
  };
}

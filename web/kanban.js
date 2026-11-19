// Tableau Kanban, comme Trello : des colonnes de cartes, glissées d'une colonne à l'autre. Une carte ouverte (fenêtre)
// a une description en haut, des checklists (une ou plusieurs), des commentaires signés et datés, une couleur.
//
// L'écran, en trois parties : le modèle (kanban-board.js, sans écran, testé sans navigateur), l'affichage
// (kanban-view.js) et ce module, qui tient l'état de la saisie, traduit chaque geste en opération sur le modèle et
// enregistre le tableau entier (synced-document.js, version vérifiée).

import { pageUrl } from "./api-client.js";
import { notify } from "./notify.js";
import { el } from "./dom.js";
import { dateTime, today } from "./dates.js";
import { kanbanFilter } from "./kanban-filter.js";
import { closeModal, modalDialog, openModal } from "./modal.js";
import { confirmDialog } from "./confirm.js";
import { syncedDocument } from "./synced-document.js";
import { mergeBoard } from "./merge-board.js";
import * as model from "./kanban-board.js";
import { renderBoard, renderCardDialog } from "./kanban-view.js";

// Les réglages de la carte ouverte (couleur, échéance, tags) : chacun change la carte, puis enregistre.
function cardSettings(card, save, edit) {
  return {
    setColor: (color) => (model.setColor(card(), color), save()),
    setDue: (day) => model.setDue(card(), day) && save(),
    addTag: (name) => model.addTag(card(), name) && (edit("tag"), save()), // le champ reste ouvert : le tag suivant
    removeTag: (name) => (model.removeTag(card(), name), save()),
  };
}

export async function attachKanban({ container, workspace, pageId, api, login }) {
  const url = pageUrl(workspace, "kanban", pageId);
  const loaded = await api(url);
  let columns = loaded.columns;
  let addingCardTo = null; // colonne où l'on saisit une nouvelle carte
  let addingColumn = false;
  let opened = null; // [colonne, carte] de la carte ouverte
  let editing = null; // ce qu'on modifie dans la carte ouverte (voir kanban-view.js renderCardDialog)
  let dragging = null; // { kind: "card", column, index } ou { kind: "column", index }

  const board = el("div", { class: "kanban", role: "region", "aria-label": "Tableau Kanban" });
  const dialog = modalDialog({ class: "kanban-dialog", "aria-label": "Carte" }, [], () => closeCard());
  const find = kanbanFilter({ onChange: () => render() }); // cache les cartes qui ne contiennent pas le mot ou les tags cochés
  container.replaceChildren(find.el, board, dialog);

  // --- Enregistrement : le tableau entier, un enregistrement à la fois (synced-document.js) ---

  const plain = (of = columns) => JSON.parse(JSON.stringify(of, (key, value) => (key.endsWith("_blocks") ? undefined : value)));
  const doc = syncedDocument({
    api, url, field: "columns", version: loaded.version,
    content: () => columns,
    plain,
    adopt,
    notify,
    labels: {
      kept: "Le tableau sera enregistré au prochain changement.",
      reloaded: "Le tableau est rechargé.",
      merged: "Le tableau avait changé ailleurs : vos changements sont ajoutés aux siens.",
    },
    // Changé ailleurs pendant une saisie ou avec une carte ouverte : relu à la fermeture.
    paused: () => opened || addingCardTo !== null || addingColumn || board.querySelector("input:focus, textarea:focus"),
  });
  // reload : relu ensuite, quand l'affichage dépend du serveur (description mise en forme, commentaire signé).
  // Changé ailleurs entre-temps : nos changements et les siens sont fusionnés, s'ils ne touchent pas la même colonne.
  function save({ reload = false } = {}) {
    doc.save({ reload, resolve: (fresh, sent, base) => mergeBoard(base, sent, plain(fresh.columns)) });
    render();
  }

  function adopt(fresh) {
    columns = fresh.columns;
    if (opened && !columns[opened[0]]?.cards[opened[1]]) closeCard();
    render();
  }

  // --- Affichage ---

  const ui = () => ({
    columns, workspace, login, addingCardTo, addingColumn, opened, editing, find, today: today(), card: opened && columns[opened[0]].cards[opened[1]],
  });

  function render() {
    renderBoard(board, ui(), act);
    if (opened) renderCard();
  }

  const renderCard = () => renderCardDialog(dialog, ui(), act);
  const card = () => columns[opened[0]].cards[opened[1]];

  // --- Gestes : chacun change le modèle, puis enregistre (ou seulement redessine) ---

  const act = {
    redraw: render,
    isDragging: (kind) => dragging?.kind === kind,
    startDrag: (what) => (dragging = what),

    // Colonnes
    startAddingColumn: () => ((addingColumn = true), render()),
    stopAddingColumn: () => ((addingColumn = false), render()),
    addColumn: (title) => (model.addColumn(columns, title), (addingColumn = false), save()),
    renameColumn: (i, title) => (model.renameColumn(columns, i, title) ? save() : render()),
    deleteColumn: async (i) => {
      const count = columns[i].cards.length;
      if (count) {
        const ok = await confirmDialog({
          title: "Supprimer cette colonne ?",
          message: `« ${columns[i].title} » sera supprimée, avec ${count} carte${count > 1 ? "s" : ""}.`,
          confirm: "Supprimer",
        });
        if (!ok) return;
      }
      model.deleteColumn(columns, i);
      save();
    },
    dropColumn: (to) => {
      const from = dragging.index;
      dragging = null;
      model.moveColumn(columns, from, to) ? save() : render();
    },

    // Cartes
    startAddingCard: (i) => ((addingCardTo = i), render()),
    stopAddingCard: () => ((addingCardTo = null), render()),
    addCard: (i, title) => (model.addCard(columns, i, title), save()),
    dropCard: (toColumn, toIndex) => {
      const from = dragging;
      dragging = null;
      model.moveCard(columns, from, toColumn, toIndex) ? save() : render();
    },
    openCard: (i, j) => {
      opened = [i, j];
      editing = null;
      renderCard();
      openModal(dialog);
    },
    closeCard,

    // La carte ouverte
    edit: (what) => ((editing = what), renderCard()),
    renameCard: (title) => model.renameCard(card(), title) && save(),
    ...cardSettings(card, save, (what) => (editing = what)),
    deleteCard: async () => {
      const ok = await confirmDialog({ title: "Supprimer cette carte ?", message: `« ${card().title} » sera supprimée.`, confirm: "Supprimer" });
      if (!ok) return;
      const [i, j] = opened;
      closeCard();
      model.deleteCard(columns, i, j);
      save();
    },
    setDescription: (markdown) => {
      model.setDescription(card(), markdown);
      editing = null;
      save({ reload: true }); // relue : le serveur la donne mise en forme
    },
    addChecklist: (name) => (model.addChecklist(card(), name), (editing = null), save()),
    renameChecklist: (k, name) => (model.renameChecklist(card(), k, name), (editing = null), save()),
    deleteChecklist: (k) => (model.deleteChecklist(card(), k), save()),
    addItem: (k, text) => (model.addItem(card(), k, text), save()),
    setDone: (k, n, done) => (model.setDone(card(), k, n, done), save()),
    deleteItem: (k, n) => (model.deleteItem(card(), k, n), save()),
    comment: (text) => model.addComment(card(), login, dateTime(), text) && save({ reload: true }), // relu : signé par le wiki
    editComment: (n, text) => {
      if (!model.editComment(card(), n, text)) return;
      editing = null;
      save();
    },
    deleteComment: (n) => (model.deleteComment(card(), n), save()),
  };

  function closeCard() {
    opened = null;
    editing = null;
    closeModal(dialog);
    doc.resume();
  }

  dialog.addEventListener("close", () => {
    if (opened) closeCard();
    render();
  });

  render();
  return { refresh: () => doc.refresh() };
}

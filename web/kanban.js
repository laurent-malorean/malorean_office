// Tableau Kanban, comme Trello : des colonnes de cartes, glissées d'une colonne à l'autre. Une carte ouverte (fenêtre)
// a une description en haut, des checklists (une ou plusieurs), des commentaires signés et datés, une couleur.
//
// L'écran, en trois parties : le modèle (kanban-board.js, sans écran, testé sans navigateur), l'affichage
// (kanban-view.js) et ce module, qui tient l'état de la saisie, traduit chaque geste en opération sur le modèle et
// l'enregistre : chaque carte est une page à elle, un geste n'envoie que ce qu'il touche (pending-saves.js, dans l'ordre).

import { pageUrl } from "./api-client.js";
import { notify } from "./notify.js";
import { el } from "./dom.js";
import { today } from "./dates.js";
import { cardGestures } from "./card-gestures.js";
import { kanbanFilter } from "./kanban-filter.js";
import { closeModal, modalDialog, openModal } from "./modal.js";
import { confirmDialog } from "./confirm.js";
import { pendingSaves } from "./pending-saves.js";
import * as model from "./kanban-board.js";
import { renderBoard, renderCardDialog } from "./kanban-view.js";

// Une carte telle qu'elle s'enregistre : ses champs, sans ce qui ne sert qu'à l'affichage.
const cardBody = ({ version, title, description, checklists, comments, color, due, tags }) =>
  ({ version, title, description, checklists, comments, color, due, tags });

// Chaque colonne garde le nom que le serveur lui connaît (was) : renommée à l'écran, elle garde ses cartes.
const known = (columns) => columns.map((column) => ({ ...column, was: column.title }));

// Le tableau lu est-il celui de l'écran ? (sans le nom connu des colonnes, qui ne sert qu'à l'écran)
const same = (fresh, shown) => JSON.stringify(fresh) === JSON.stringify(shown.map(({ was, ...column }) => column));

// Les enregistrements des gestes : chacun lit l'état de l'écran au moment de partir (une carte ajoutée juste avant a son id) et
// garde les versions que le serveur rend. run(geste, relire) : relire le tableau après, quand l'affichage dépend du serveur
// (commentaire signé, description mise en forme, cartes d'une colonne renommée ou supprimée).
function boardSaving({ api, workspace, pageId, columns, run }) {
  const url = (route, id = pageId) => pageUrl(workspace, route, id);
  const placed = (column, { versions }) => column.cards.forEach((c) => (c.version = versions[c.id] ?? c.version));
  return {
    addCard: (column, card) => run(async () => Object.assign(card, await api(url("kanban-cards"), { method: "POST", body: { column: column.title, title: card.title } }))),
    saveCard: (card, { reload = false } = {}) => run(async () => card.id && (card.version = (await api(url("kanban-card", card.id), { method: "PUT", body: cardBody(card) })).version), reload),
    deleteCard: (card) => run(async () => card.id && api(url("kanban-card", card.id), { method: "DELETE" })),
    placeCards: (column) => run(async () => placed(column, await api(url("kanban-order"), { method: "PUT", body: { column: column.title, cards: column.cards.map((c) => c.id).filter(Boolean) } }))),
    saveColumns: () => run(async () => {
      await api(url("kanban-columns"), { method: "PUT", body: { columns: columns().map((c) => ({ name: c.title, was: c.was ?? null })) } });
      for (const column of columns()) column.was = column.title;
    }, true),
  };
}

export async function attachKanban({ container, workspace, pageId, api, login }) {
  const boardUrl = pageUrl(workspace, "kanban", pageId);
  let columns = known((await api(boardUrl)).columns);
  let addingCardTo = null; // colonne où l'on saisit une nouvelle carte
  let addingColumn = false;
  let opened = null; // la carte ouverte
  let editing = null; // ce qu'on modifie dans la carte ouverte (voir kanban-view.js renderCardDialog)
  let dragging = null; // { kind: "card", column, index } ou { kind: "column", index }
  let stale = false; // le tableau a changé ailleurs pendant une saisie : relu à sa fin
  let reload = false; // un geste en cours d'enregistrement demande de relire le tableau ensuite

  const board = el("div", { class: "kanban", role: "region", "aria-label": "Tableau Kanban" });
  const dialog = modalDialog({ class: "kanban-dialog", "aria-label": "Carte" }, [], () => closeCard());
  const find = kanbanFilter({ onChange: () => render() }); // cache les cartes qui ne contiennent pas le mot ou les tags cochés
  container.replaceChildren(find.el, board, dialog);

  // --- Enregistrement : geste par geste ; la file vidée, le tableau est relu si un geste le demande ---

  // Une saisie ou un glisser en cours : le tableau redessiné les interromprait.
  const typing = () => dragging || addingCardTo !== null || addingColumn || container.querySelector("input:focus, textarea:focus");
  const saves = pendingSaves({
    kept: (error) => notify(`${error.message} Le changement sera enregistré au prochain geste.`, "error"),
    refused: (error) => (notify(`${error.message} Le tableau est rechargé.`, "error"), reread({ force: true })),
    saved: () => (reload ? ((reload = false), reread({ evenOpened: true })) : resume()),
  });
  const run = (op, needsReload = false) => ((reload ||= needsReload), render(), saves.run(op));
  const save = boardSaving({ api, workspace, pageId, columns: () => columns, run });

  // Relit le tableau, sauf pendant une saisie ou un enregistrement (relu à leur fin) ; une carte ouverte ne se relit qu'après
  // un de ses enregistrements (evenOpened), un changement venu d'ailleurs attend sa fermeture. Un geste fait pendant la
  // relecture l'emporte : elle est ignorée.
  async function refresh({ force = false, evenOpened = false } = {}) {
    if (!force && (saves.pending || typing() || (opened && !evenOpened))) return void (stale = true);
    const asked = saves.changes;
    const fresh = await api(boardUrl);
    if (!force && (asked !== saves.changes || saves.pending || typing())) return void (stale = true);
    stale = false;
    if (same(fresh.columns, columns)) return; // nos propres enregistrements, revenus par la mise à jour en direct : rien à redessiner
    columns = known(fresh.columns);
    const was = opened;
    opened &&= columns.flatMap((column) => column.cards).find((c) => c.id === opened.id) ?? null;
    if (was && !opened) closeCard(); // supprimée ailleurs
    render();
  }
  const reread = (options) => refresh(options).catch((error) => notify(error.message, "error"));
  const resume = () => stale && reread();

  // --- Affichage ---

  const ui = () => ({ columns, workspace, login, addingCardTo, addingColumn, opened, editing, find, today: today(), card: opened });
  function render() {
    renderBoard(board, ui(), act);
    if (opened) renderCard();
  }
  const renderCard = () => renderCardDialog(dialog, ui(), act);
  const card = () => opened;

  // --- Gestes : chacun change le modèle, puis enregistre ce qu'il touche ---

  const act = {
    redraw: render,
    isDragging: (kind) => dragging?.kind === kind,
    startDrag: (what) => (dragging = what),

    // Colonnes
    startAddingColumn: () => ((addingColumn = true), render()),
    stopAddingColumn: () => ((addingColumn = false), render(), resume()),
    addColumn: (title) => (model.addColumn(columns, title), (addingColumn = false), save.saveColumns()),
    renameColumn: (i, title) => (model.renameColumn(columns, i, title) ? save.saveColumns() : render()),
    deleteColumn: async (i) => {
      const count = columns[i].cards.length;
      const message = `« ${columns[i].title} » sera supprimée, avec ${count} carte${count > 1 ? "s" : ""}.`;
      if (count && !(await confirmDialog({ title: "Supprimer cette colonne ?", message, confirm: "Supprimer" }))) return;
      model.deleteColumn(columns, i);
      save.saveColumns();
    },
    dropColumn: (to) => {
      const from = dragging.index;
      dragging = null;
      model.moveColumn(columns, from, to) ? save.saveColumns() : render();
    },

    // Cartes
    startAddingCard: (i) => ((addingCardTo = i), render()),
    stopAddingCard: () => ((addingCardTo = null), render(), resume()),
    addCard: (i, title) => (model.addCard(columns, i, title), save.addCard(columns[i], columns[i].cards.at(-1))),
    dropCard: (toColumn, toIndex) => {
      const from = dragging;
      dragging = null;
      model.moveCard(columns, from, toColumn, toIndex) ? save.placeCards(columns[toColumn]) : render();
    },
    openCard: (i, j) => ((opened = columns[i].cards[j]), (editing = null), renderCard(), openModal(dialog)),
    closeCard,

    // La carte ouverte
    edit: (what) => ((editing = what), renderCard()),
    renameCard: (title) => model.renameCard(card(), title) && save.saveCard(card()),
    setColor: (color) => (model.setColor(card(), color), save.saveCard(card())),
    setDue: (day) => model.setDue(card(), day) && save.saveCard(card()),
    deleteCard: async () => {
      if (!(await confirmDialog({ title: "Supprimer cette carte ?", message: `« ${card().title} » sera supprimée.`, confirm: "Supprimer" }))) return;
      const gone = card();
      closeCard();
      const i = columns.findIndex((column) => column.cards.includes(gone));
      model.deleteCard(columns, i, columns[i].cards.indexOf(gone));
      save.deleteCard(gone);
    },
    setDescription: (markdown) => (model.setDescription(card(), markdown), (editing = null), save.saveCard(card(), { reload: true })),
    ...cardGestures({ target: card, apply: (change, options) => change() !== false && save.saveCard(card(), options), setEditing: (what) => (editing = what), login: () => login }),
  };

  function closeCard() {
    opened = null;
    editing = null;
    closeModal(dialog);
    resume();
  }

  // Un glisser fini, lâché ou non : le tableau se relit s'il a changé pendant ce temps.
  board.addEventListener("dragend", () => ((dragging = null), resume()));
  dialog.addEventListener("close", () => {
    if (opened) closeCard();
    render();
  });

  render();
  return { refresh: () => refresh() };
}

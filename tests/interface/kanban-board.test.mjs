// Kanban : déplacer une carte ou une colonne (glisser-déposer).
import { test } from "node:test";
import assert from "node:assert/strict";
import { moveCard, moveColumn } from "../../web/kanban-board.js";

const board = () => [
  { title: "À faire", cards: [{ title: "a" }, { title: "b" }, { title: "c" }] },
  { title: "Fait", cards: [{ title: "d" }] },
];
const titles = (columns) => columns.map((c) => [c.title, c.cards.map((card) => card.title)]);

test("une carte va dans une autre colonne, à l'endroit lâché", () => {
  const columns = board();
  assert.equal(moveCard(columns, { column: 0, index: 1 }, 1, 0), true);
  assert.deepEqual(titles(columns), [["À faire", ["a", "c"]], ["Fait", ["b", "d"]]]);
});

test("une carte descend dans sa colonne : sa place compte comme déjà libérée", () => {
  const columns = board();
  moveCard(columns, { column: 0, index: 0 }, 0, 3);
  assert.deepEqual(titles(columns)[0], ["À faire", ["b", "c", "a"]]);
});

test("une carte lâchée à sa place ne change rien", () => {
  const columns = board();
  assert.equal(moveCard(columns, { column: 0, index: 1 }, 0, 2), false);
  assert.deepEqual(titles(columns), titles(board()));
});

test("une colonne change de place ; lâchée à sa place, rien ne change", () => {
  const columns = board();
  assert.equal(moveColumn(columns, 1, 1), false);
  assert.equal(moveColumn(columns, 0, 2), true);
  assert.deepEqual(columns.map((c) => c.title), ["Fait", "À faire"]);
});

// --- Les autres opérations du tableau ---
import * as kanban from "../../web/kanban-board.js";

test("colonnes : ajouter, renommer (seulement si le titre change), supprimer", () => {
  const columns = board();
  kanban.addColumn(columns, "En revue");
  assert.equal(kanban.renameColumn(columns, 2, " En revue "), false);
  assert.equal(kanban.renameColumn(columns, 2, "Revue"), true);
  kanban.deleteColumn(columns, 0);
  assert.deepEqual(columns.map((c) => c.title), ["Fait", "Revue"]);
});

test("cartes : ajouter (vide), renommer, colorer, décrire, supprimer", () => {
  const columns = board();
  kanban.addCard(columns, 1, "e");
  const card = columns[1].cards[1];
  assert.deepEqual(card, { title: "e", description: "", checklists: [], comments: [], color: "" });
  assert.equal(kanban.renameCard(card, "e"), false);
  assert.equal(kanban.renameCard(card, " Étape "), true);
  kanban.setColor(card, "rouge");
  kanban.setDescription(card, "  Pour **lundi**. \n");
  assert.deepEqual([card.title, card.color, card.description], ["Étape", "rouge", "Pour **lundi**."]);
  kanban.deleteCard(columns, 1, 1);
  assert.deepEqual(titles(columns)[1], ["Fait", ["d"]]);
});

test("checklists : ajouter, renommer, éléments cochés, avancement de la carte", () => {
  const card = { title: "c", description: "", checklists: [], comments: [], color: "" };
  kanban.addChecklist(card, "Préparation");
  kanban.addItem(card, 0, "Slides");
  kanban.addItem(card, 0, "Répétition");
  kanban.setDone(card, 0, 0, true);
  kanban.renameChecklist(card, 0, "Avant");
  kanban.addChecklist(card, "Matériel");
  kanban.addItem(card, 1, "Micro");
  assert.deepEqual(kanban.progress(card.checklists[0]), { done: 1, total: 2, percent: 50 });
  assert.deepEqual(kanban.cardProgress(card), { done: 1, total: 3 });
  kanban.deleteItem(card, 0, 1);
  kanban.deleteChecklist(card, 1);
  assert.deepEqual(card.checklists, [{ name: "Avant", items: [{ text: "Slides", done: true }] }]);
});

test("commentaires : ajouter, modifier, supprimer ; un texte vide ne change rien", () => {
  const card = { title: "c", description: "", checklists: [], comments: [], color: "" };
  assert.equal(kanban.addComment(card, "laurent", "2026-10-24 10:12", "  "), false);
  kanban.addComment(card, "laurent", "2026-10-24 10:12", " Penser au micro ");
  assert.equal(kanban.editComment(card, 0, " "), false);
  kanban.editComment(card, 0, "Penser au câble");
  assert.deepEqual(card.comments, [{ author: "laurent", date: "2026-10-24 10:12", text: "Penser au câble" }]);
  kanban.deleteComment(card, 0);
  assert.deepEqual(card.comments, []);
});

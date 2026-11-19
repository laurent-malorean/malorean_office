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

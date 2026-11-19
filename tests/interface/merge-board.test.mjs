// Kanban : fusionner nos changements avec ceux faits ailleurs entre-temps (une IA, un autre onglet), carte par carte.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mergeBoard } from "../../web/merge-board.js";

const card = (title, extra = {}) => ({ title, description: "", checklists: [], comments: [], color: "", ...extra });
const column = (title, ...cards) => ({ title, cards });
const titles = (board) => board.map((c) => [c.title, c.cards.map((k) => k.title + (k.color ? `:${k.color}` : ""))]);
const base = () => [column("À faire", card("a"), card("b")), column("Fait", card("c"))];

test("dans la même colonne, chacun a changé sa carte : les deux changements sont gardés", () => {
  const mine = base();
  mine[0].cards[0].color = "rouge";
  const theirs = base();
  theirs[0].cards[1].color = "vert";
  assert.deepEqual(titles(mergeBoard(base(), mine, theirs)), [["À faire", ["a:rouge", "b:vert"]], ["Fait", ["c"]]]);
});

test("chacun a ajouté une carte dans la même colonne : les deux y sont, la nôtre après celle qui la précédait", () => {
  const mine = base();
  mine[0].cards.splice(1, 0, card("à moi"));
  const theirs = base();
  theirs[0].cards.push(card("d'ailleurs"));
  assert.deepEqual(titles(mergeBoard(base(), mine, theirs))[0], ["À faire", ["a", "à moi", "b", "d'ailleurs"]]);
});

test("une carte déplacée vers une autre colonne, pendant qu'une autre carte de sa colonne changeait ailleurs", () => {
  const mine = base();
  mine[1].cards.push(mine[0].cards.shift());
  const theirs = base();
  theirs[0].cards[1].comments.push({ author: "ia", date: "2026-10-24 10:00", text: "ok" });
  const merged = mergeBoard(base(), mine, theirs);
  assert.deepEqual(titles(merged), [["À faire", ["b"]], ["Fait", ["c", "a"]]]);
  assert.equal(merged[0].cards[0].comments.length, 1);
});

test("la même carte changée des deux côtés, différemment : pas de fusion", () => {
  const mine = base();
  mine[0].cards[0].color = "rouge";
  const theirs = base();
  theirs[0].cards[0].color = "vert";
  assert.equal(mergeBoard(base(), mine, theirs), null);
});

test("une carte supprimée d'un côté et modifiée de l'autre : pas de fusion", () => {
  const mine = base();
  mine[0].cards.shift();
  const theirs = base();
  theirs[0].cards[0].description = "précisée";
  assert.equal(mergeBoard(base(), mine, theirs), null);
});

test("une carte supprimée d'un côté, sans changement de l'autre : supprimée", () => {
  const mine = base();
  const theirs = base();
  theirs[0].cards.pop();
  mine[1].cards[0].color = "cyan";
  assert.deepEqual(titles(mergeBoard(base(), mine, theirs)), [["À faire", ["a"]], ["Fait", ["c:cyan"]]]);
});

test("les colonnes changées des deux côtés (ajout, renommage) : pas de fusion", () => {
  const mine = [...base(), column("Revue")];
  const theirs = base();
  theirs[0].title = "Backlog";
  assert.equal(mergeBoard(base(), mine, theirs), null);
});

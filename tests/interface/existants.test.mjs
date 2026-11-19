// Les modules de l'interface sans écran : opération refaite sur une page changée ailleurs, fusion de tableaux,
// file d'enregistrement, mise en forme de la saisie.
import { test } from "node:test";
import assert from "node:assert/strict";
import { rebaseEdit } from "../../web/rebase-edit.js";
import { mergeBoard } from "../../web/merge-board.js";
import { saveQueue } from "../../web/save-queue.js";
import { indent, outdent, toggleWrap } from "../../web/text-editing.js";

test("une modification de bloc est refaite à la place où le bloc se trouve maintenant", () => {
  const before = ["a", "b"];
  const after = ["ajouté", "a", "b"];
  assert.deepEqual(rebaseEdit({ action: "replace", position: 1, markdown: "B" }, before, after).edit.position, 2);
  assert.deepEqual(rebaseEdit({ action: "insert", position: 2, markdown: "c" }, before, after).edit.position, 3);
});

test("un bloc remplacé qui a changé ailleurs n'est pas écrasé : le texte saisi est gardé à côté", () => {
  const rebased = rebaseEdit({ action: "replace", position: 0, markdown: "le mien" }, ["a"], ["le leur"]);
  assert.deepEqual(rebased, { edit: { action: "insert", position: 0, markdown: "le mien" }, kept: true });
  assert.equal(rebaseEdit({ action: "delete", position: 1 }, ["a", "b", "c"], ["x", "le leur", "y"]), null); // voisins changés
});

test("deux tableaux changés chacun de leur côté sont fusionnés ; la même carte changée des deux côtés, non", () => {
  const base = [{ title: "A", cards: [{ title: "x" }] }, { title: "B", cards: [] }];
  const mine = [{ title: "A", cards: [{ title: "x", color: "rouge" }] }, { title: "B", cards: [] }];
  const theirs = [{ title: "A", cards: [{ title: "x" }] }, { title: "B", cards: [{ title: "y" }] }];
  assert.deepEqual(mergeBoard(base, mine, theirs), [mine[0], theirs[1]]);
  assert.equal(mergeBoard(base, mine, [{ title: "A", cards: [{ title: "x", color: "vert" }] }, base[1]]), null);
});

test("une tâche en échec est signalée et la suivante part quand même", async () => {
  const reported = [];
  const done = [];
  const queue = saveQueue((error) => reported.push(error.message));
  queue(async () => {
    throw new Error("coupure");
  });
  await queue(async () => done.push("suivante"));
  assert.deepEqual([reported, done], [["coupure"], ["suivante"]]);
});

test("Tab décale une puce sous la précédente, Maj+Tab la remonte ; ⌘B met en gras la sélection", () => {
  const state = { value: "- a\n- b", start: 5, end: 5 };
  const indented = indent(state, 1);
  assert.equal(indented.value, "- a\n  - b");
  assert.equal(outdent(indented, 1).value, "- a\n- b");
  assert.equal(toggleWrap({ value: "un mot", start: 3, end: 6 }, "**").value, "un **mot**");
});

test("un bloc à supprimer ou à déplacer qui a changé ailleurs est retrouvé entre ses voisins", () => {
  const before = ["a", "b", "c"];
  const after = ["ajouté", "a", "b modifié", "c"];
  assert.deepEqual(rebaseEdit({ action: "delete", position: 1 }, before, after), { edit: { action: "delete", position: 2 }, kept: false, changed: true });
  assert.deepEqual(rebaseEdit({ action: "move", position: 1, offset: 1 }, before, after).edit, { action: "move", position: 2, offset: 1 });
  assert.equal(rebaseEdit({ action: "delete", position: 0 }, ["a", "b"], ["a modifié", "b"]).edit.position, 0); // premier bloc
  assert.equal(rebaseEdit({ action: "delete", position: 1 }, ["a", "b"], ["a", "b modifié"]).edit.position, 1); // dernier bloc
});

test("un bloc dont les voisins ont changé aussi n'est pas retrouvé : rien n'est fait", () => {
  assert.equal(rebaseEdit({ action: "delete", position: 1 }, ["a", "b", "c"], ["a", "x", "y", "c"]), null);
  assert.equal(rebaseEdit({ action: "delete", position: 1 }, ["a", "b", "c"], ["z", "b2", "c2"]), null);
});

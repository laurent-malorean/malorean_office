// Carte mentale : l'arbre des nœuds, désignés par leur chemin ([0] la première racine, [0, 1] son deuxième enfant).
import { test } from "node:test";
import assert from "node:assert/strict";
import { isInside, moveNode, nodeAt, removeIn, samePath } from "../../web/mindmap-tree.js";

const map = () => [
  { text: "A", x: 0, y: 0, children: [{ text: "A1", children: [] }, { text: "A2", children: [] }] },
  { text: "B", x: 0, y: 160, children: [] },
];
const texts = (nodes) => nodes.map((n) => (n.children.length ? [n.text, texts(n.children)] : n.text));

test("un nœud se trouve par son chemin", () => {
  assert.equal(nodeAt(map(), [0, 1]).text, "A2");
  assert.ok(isInside([0, 1], [0]) && !isInside([1], [0]));
  assert.ok(samePath([0, 1], [0, 1]) && !samePath([0], [0, 1]));
});

test("un nœud est retiré seulement s'il porte encore ce titre", () => {
  const roots = map();
  assert.equal(removeIn(roots, [0, 0], "Autre"), false);
  removeIn(roots, [0, 0], "A1");
  assert.deepEqual(texts(roots), [["A", ["A2"]], "B"]);
});

test("déplacer un nœud sous un autre parent, avant ou après un frère", () => {
  const roots = map();
  assert.equal(moveNode(roots, [0, 0], { path: [1], place: "child" }), true);
  assert.deepEqual(texts(roots), [["A", ["A2"]], ["B", ["A1"]]]);
  moveNode(roots, [1, 0], { path: [0, 0], place: "before" });
  assert.deepEqual(texts(roots), [["A", ["A1", "A2"]], "B"]);
});

test("une racine posée ailleurs garde sa place ; un nœud sorti devient une racine à l'endroit lâché", () => {
  const roots = map();
  moveNode(roots, [1], null, 40.123, 300);
  assert.deepEqual([roots[1].x, roots[1].y], [40.1, 300]);
  moveNode(roots, [0, 1], null, 10, 20);
  assert.deepEqual(roots.map((r) => [r.text, r.x, r.y]), [["A", 0, 0], ["B", 40.1, 300], ["A2", 10, 20]]);
});

test("rien ne change quand le nœud revient à sa place", () => {
  const roots = map();
  assert.equal(moveNode(roots, [0, 0], { path: [0], place: "child" }), false);
  assert.equal(moveNode(roots, [0, 0], { path: [0, 0], place: "after" }), false);
  assert.deepEqual(texts(roots), texts(map()));
});

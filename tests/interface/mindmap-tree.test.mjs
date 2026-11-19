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

// --- Les opérations de la carte, et leur reprise sur une autre version (conflit) ---
import * as tree from "../../web/mindmap-tree.js";

test("nouvelle racine, nouvel enfant (la branche se déplie), nouveau frère : chacun rend le chemin du nœud créé", () => {
  const roots = map();
  roots[0].folded = true;
  assert.deepEqual(tree.newChild(roots, [0]), [0, 2]);
  assert.equal(roots[0].folded, false);
  assert.deepEqual(tree.newSibling(roots, [0, 0]), [0, 1]);
  assert.deepEqual(tree.newSibling(roots, [1], 300), [2]);
  assert.deepEqual([roots[2].x, roots[2].y], [0, 340]); // sous la branche de la racine, à l'écart prévu
  assert.deepEqual(tree.newRoot(roots, 10.04, 20), [3]);
  assert.deepEqual(texts(roots), [["A", ["A1", "", "A2", ""]], "B", "", ""]);
});

test("le texte saisi : le titre sur la première ligne, la note sur les suivantes", () => {
  assert.deepEqual(tree.parseInput("  Titre \n\n- a\n- b  \n\n"), { text: "Titre", note: "- a\n- b" });
  const node = { text: "x", note: "vieille", children: [] };
  assert.equal(tree.writeText(node, "Titre", ""), true);
  assert.deepEqual(node, { text: "Titre", children: [] });
  assert.equal(tree.writeText(node, "Titre", ""), false);
});

test("une couleur, et sa reprise sur une version où le nœud a encore le même titre", () => {
  const roots = map();
  assert.equal(tree.setColor(roots, [0, 1], "vert"), true);
  assert.equal(tree.setColor(roots, [0, 1], "vert"), false);
  const other = map();
  assert.notEqual(tree.repaint(other, [0, 1], "A2", "vert"), false);
  assert.equal(other[0].children[1].color, "vert");
  assert.equal(tree.repaint(other, [0, 1], "Autre titre", "vert"), false);
  tree.setColor(roots, [0, 1], "");
  assert.equal("color" in roots[0].children[1], false);
});

test("un nœud ajouté ou modifié, refait sur une autre version", () => {
  const other = map();
  tree.replayAdded(other, [0, 1], { text: "Nouveau", children: [{ text: "perdu", children: [] }] });
  assert.deepEqual(texts(other)[0], ["A", ["A1", "Nouveau", "A2"]]);
  assert.equal(tree.replayEdited(other, [0, 0], "A1", "A1 bis", "note"), undefined);
  assert.deepEqual([other[0].children[0].text, other[0].children[0].note], ["A1 bis", "note"]);
  assert.equal(tree.replayEdited(other, [0, 0], "plus ce titre", "x", ""), false);
});

test("les branches repliées : leurs chemins gardés, puis reposés sur la carte", () => {
  const roots = map();
  roots[0].folded = true;
  assert.deepEqual(tree.foldedPaths(roots), ["0"]);
  const fresh = map();
  tree.restoreFolds(fresh, ["0", "1", "9.9"]); // une racine sans enfants ne se replie pas ; un chemin disparu est ignoré
  assert.deepEqual([fresh[0].folded, fresh[1].folded], [true, undefined]);
});

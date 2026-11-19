// Carte mentale : la mise en page (calculée d'après les tailles mesurées à l'écran) et la vue (zoom, cadrage).
import { test } from "node:test";
import assert from "node:assert/strict";
import { fitView, layout, levelWidths, zoomAt } from "../../web/mindmap-layout.js";

const node = (text, children = [], note) => ({ text, children, ...(note ? { note } : {}) });
const shown = (n) => (n.folded ? [] : n.children);
const sizes = (h = 30) => () => ({ w: 100, h });

test("la largeur d'un niveau est celle de son nœud le plus exigeant, dans l'arbre de chaque racine", () => {
  const wanted = { "0": 120, "0.0": 80, "0.1": 150, "1": 60 };
  assert.deepEqual(levelWidths(["0", "0.0", "0.1", "1"], (key) => wanted[key]), [[120, 150], [60]]);
});

test("les enfants sont à droite de leur parent, centrés sur lui, séparés par l'écart prévu", () => {
  const roots = [{ ...node("A", [node("A1"), node("A2")]), x: 0, y: 0 }];
  const boxes = layout(roots, { shown, size: sizes(30), levels: [[100, 100]] });
  const [a, a1, a2] = ["0", "0.0", "0.1"].map((key) => boxes.get(key));
  assert.deepEqual([a.x, a.y], [0, 0]);
  assert.equal(a1.x, 100 + 48); // largeur du niveau + écart minimal
  assert.equal(a2.y - a1.y, 30 + 12); // hauteur + écart entre frères
  assert.equal((a1.y + a2.y + 30) / 2, a.y + 15); // la branche est centrée sur son parent
});

test("deux frères dont l'un a une note sont plus écartés ; une branche repliée ne prend pas de place", () => {
  const roots = [{ ...node("A", [node("A1", [], "une note"), node("A2")]), x: 0, y: 0 }];
  const boxes = layout(roots, { shown, size: sizes(30), levels: [[100, 100]] });
  assert.equal(boxes.get("0.1").y - boxes.get("0.0").y, 30 + 20);
  roots[0].folded = true;
  assert.deepEqual([...layout(roots, { shown, size: sizes(30), levels: [[100, 100]] }).keys()], ["0"]);
});

test("zoomer garde fixe le point visé ; le zoom reste dans ses limites", () => {
  const view = zoomAt({ x: 0, y: 0, scale: 1 }, 2, 100, 50);
  assert.deepEqual(view, { x: -100, y: -50, scale: 2 });
  assert.equal(zoomAt(view, 99, 0, 0).scale, 3);
  assert.equal(zoomAt(view, 0.001, 0, 0).scale, 0.2);
});

test("tout afficher : la carte entière, centrée dans la surface", () => {
  const boxes = new Map([["0", { x: 0, y: 0, w: 200, h: 100 }]]);
  const view = fitView(boxes, 480, 280);
  assert.equal(view.scale, 1.5); // jamais plus que 1,5
  assert.deepEqual([view.x, view.y], [(480 - 300) / 2, (280 - 150) / 2]);
});

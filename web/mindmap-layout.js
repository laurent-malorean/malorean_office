// Carte mentale : la mise en page, sans l'écran. Les tailles des nœuds sont mesurées à l'écran (mindmap-view.js) ;
// d'après elles, ce module place chaque nœud : les enfants à droite de leur parent, centrés sur lui ; dans l'arbre
// d'une racine, les nœuds d'un même niveau forment une colonne. Et la vue : zoom, cadrage.

// Écart entre deux colonnes : 30 % de la plus grande hauteur que parcourt un lien entre elles, de 48 à 200 px
// (un lien qui descend loin a de la place pour le faire, au lieu d'être presque vertical).
const H_GAP = 48;
const H_GAP_MAX = 200;
const H_GAP_RATIO = 0.3;
const V_GAP = 12; // entre deux frères
const V_GAP_NOTE = 20; // entre deux frères dont l'un a une note
export const ZOOM_MIN = 0.2;
export const ZOOM_MAX = 3;
const FIT_PADDING = 40;
const FIT_MAX_SCALE = 1.5;

// La largeur de chaque niveau, dans l'arbre de chaque racine : celle dont a besoin son nœud le plus exigeant.
// keys : les chemins des nœuds affichés (« 0.1.2 ») ; wanted(clé) : la largeur dont ce nœud a besoin.
export function levelWidths(keys, wanted) {
  const levels = [];
  for (const key of keys) {
    const path = key.split(".");
    const tree = (levels[path[0]] ??= []);
    const level = path.length - 1;
    tree[level] = Math.max(tree[level] ?? 0, wanted(key));
  }
  return levels;
}

// La place de chaque nœud affiché : clé (« 0.1.2 ») → { x, y, w, h, path }. shown(nœud) : ses enfants affichés
// (aucun pour une branche repliée) ; size(clé) : { w, h } mesurée ; levels : la largeur de chaque niveau.
export function layout(roots, { shown, size, levels }) {
  const gapAfter = (children, i) => (children[i].note || children[i + 1].note ? V_GAP_NOTE : V_GAP);
  const stacked = (children, heights) =>
    heights.reduce((a, b) => a + b, 0) + heights.slice(1).reduce((sum, _, i) => sum + gapAfter(children, i), 0);
  const height = (node, path) => {
    const own = size(path.join(".")).h;
    return Math.max(own, stacked(shown(node), shown(node).map((child, i) => height(child, [...path, i]))));
  };

  // 1. Hauteurs : chaque branche est centrée sur son parent.
  const centers = new Map();
  const placeY = (node, path, centerY) => {
    centers.set(path.join("."), centerY);
    const children = shown(node);
    const heights = children.map((child, i) => height(child, [...path, i]));
    let top = centerY - stacked(children, heights) / 2;
    children.forEach((child, i) => {
      placeY(child, [...path, i], top + heights[i] / 2);
      top += heights[i] + (i < children.length - 1 ? gapAfter(children, i) : 0);
    });
  };
  roots.forEach((root, i) => placeY(root, [i], root.y + size(String(i)).h / 2));

  // 2. Colonnes : l'écart après chaque niveau, d'après le lien le plus haut qui le traverse (même écart pour
  // tout le niveau, pour que les colonnes restent alignées).
  const gaps = roots.map(() => []);
  for (const [key, centerY] of centers) {
    const path = key.split(".");
    if (path.length < 2) continue;
    const parentLevel = path.length - 2;
    const rise = Math.abs(centerY - centers.get(path.slice(0, -1).join(".")));
    gaps[path[0]][parentLevel] = Math.max(gaps[path[0]][parentLevel] ?? 0, rise);
  }
  const gap = (root, level) => Math.min(H_GAP_MAX, Math.max(H_GAP, H_GAP_RATIO * (gaps[root][level] ?? 0)));
  const boxes = new Map();
  for (const [key, centerY] of centers) {
    const path = key.split(".").map(Number);
    const { w, h } = size(key);
    let x = roots[path[0]].x;
    for (let level = 0; level < path.length - 1; level++) x += levels[path[0]][level] + gap(path[0], level);
    boxes.set(key, { x, y: centerY - h / 2, w, h, path });
  }
  return boxes;
}

// La vue zoomée à scale (dans ses limites), le point (centerX, centerY) de la surface restant fixe.
export function zoomAt(view, scale, centerX, centerY) {
  const next = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, scale));
  return {
    x: centerX - ((centerX - view.x) * next) / view.scale,
    y: centerY - ((centerY - view.y) * next) / view.scale,
    scale: next,
  };
}

// La vue qui montre toute la carte, centrée dans une surface de width × height (null : carte vide).
export function fitView(boxes, width, height) {
  const all = [...boxes.values()];
  if (!all.length) return null;
  const left = Math.min(...all.map((b) => b.x));
  const top = Math.min(...all.map((b) => b.y));
  const right = Math.max(...all.map((b) => b.x + b.w));
  const bottom = Math.max(...all.map((b) => b.y + b.h));
  const fit = Math.min((width - 2 * FIT_PADDING) / (right - left), (height - 2 * FIT_PADDING) / (bottom - top));
  const scale = Math.min(FIT_MAX_SCALE, Math.max(ZOOM_MIN, fit));
  return {
    scale,
    x: (width - (right - left) * scale) / 2 - left * scale,
    y: (height - (bottom - top) * scale) / 2 - top * scale,
  };
}

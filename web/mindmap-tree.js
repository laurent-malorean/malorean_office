// Carte mentale : l'arbre des nœuds, sans l'écran. Un nœud se désigne par son chemin : [0] la première racine,
// [0, 1] son deuxième enfant. roots : les racines (chacune avec sa place x, y), modifiées sur place.

export const nodeAt = (roots, path) => path.slice(1).reduce((node, i) => node.children[i], roots[path[0]]);
export const siblingsOf = (roots, path) => (path.length === 1 ? roots : nodeAt(roots, path.slice(0, -1)).children);
export const inTree = (tree, path) => path.slice(1).reduce((node, i) => node?.children[i], tree[path[0]]);
export const isInside = (path, ancestor) => ancestor.length <= path.length && ancestor.every((v, i) => path[i] === v);
export const samePath = (a, b) => a && b && a.length === b.length && a.every((v, i) => v === b[i]);

// Retire de l'arbre le nœud de ce chemin, s'il porte encore ce titre.
export function removeIn(tree, path, text) {
  const list = path.length === 1 ? tree : inTree(tree, path.slice(0, -1))?.children;
  if (!list || list[path.at(-1)]?.text !== text) return false;
  list.splice(path.at(-1), 1);
}

// La liste (racines, ou enfants d'un parent) qui contient ce nœud, et sa place dans cette liste.
export function locate(roots, target) {
  const search = (list) => {
    const index = list.indexOf(target);
    if (index >= 0) return { list, index };
    for (const node of list) {
      const found = search(node.children);
      if (found) return found;
    }
    return null;
  };
  return search(roots);
}

// Déplace un nœud, avec sa branche : drop { path, place : « child », « before » ou « after » }, ou null pour le
// poser en racine en (dropX, dropY) (une racine posée ailleurs y prend sa nouvelle place). Rend faux si rien ne change.
export function moveNode(roots, path, drop, dropX, dropY) {
  const node = nodeAt(roots, path);
  if (!drop && path.length === 1) {
    Object.assign(roots[path[0]], { x: round(dropX), y: round(dropY) });
    return true;
  }
  if (drop && drop.place === "child" && samePath(drop.path, path.slice(0, -1))) return false;
  if (drop && drop.place !== "child" && samePath(drop.path, path)) return false;
  const target = drop && nodeAt(roots, drop.path);
  siblingsOf(roots, path).splice(path.at(-1), 1); // les chemins changent : la cible est retrouvée par elle-même
  const { x, y, ...moved } = node; // une racine qui rejoint un parent n'a plus de place à elle
  if (!drop) {
    roots.push({ ...moved, x: round(dropX), y: round(dropY) });
  } else if (drop.place === "child") {
    target.children.push(moved);
  } else {
    const where = locate(roots, target);
    where.list.splice(where.index + (drop.place === "after" ? 1 : 0), 0, moved);
  }
  return true;
}

export function countNodes(node) {
  return 1 + node.children.reduce((sum, child) => sum + countNodes(child), 0);
}

export function round(value, digits = 1) {
  return Number(value.toFixed(digits));
}

// --- Créer, écrire, colorer : chaque opération change roots sur place ---

const ROOT_GAP = 40; // sous la branche d'une racine, pour la racine créée après elle

export function newRoot(roots, x, y) {
  roots.push({ x: round(x), y: round(y), text: "", children: [] });
  return [roots.length - 1];
}

// Un nouvel enfant, à la fin des enfants (la branche se déplie pour qu'il se voie) ; rend son chemin.
export function newChild(roots, path) {
  const node = nodeAt(roots, path);
  node.folded = false;
  node.children.push({ text: "", children: [] });
  return [...path, node.children.length - 1];
}

// Un nouveau frère, juste après le nœud ; pour une racine, une racine placée sous sa branche (below : le bas de
// la branche à l'écran). Rend son chemin.
export function newSibling(roots, path, below) {
  if (path.length === 1) {
    roots.splice(path[0] + 1, 0, { x: roots[path[0]].x, y: round(below + ROOT_GAP), text: "", children: [] });
    return [path[0] + 1];
  }
  siblingsOf(roots, path).splice(path.at(-1) + 1, 0, { text: "", children: [] });
  return [...path.slice(0, -1), path.at(-1) + 1];
}

export function deleteNode(roots, path) {
  siblingsOf(roots, path).splice(path.at(-1), 1);
}

// Le texte saisi : le titre sur la première ligne, la note (facultative, en Markdown) sur les suivantes.
export function parseInput(value) {
  const [title, ...rest] = value.split("\n");
  const note = rest.map((line) => line.trimEnd()).join("\n").replace(/^\n+|\n+$/g, "");
  return { text: title.trim(), note };
}

// Écrit le titre et la note d'un nœud ; rend vrai si quelque chose a changé.
export function writeText(node, text, note) {
  const changed = node.text !== text || (node.note ?? "") !== note;
  node.text = text;
  if (note) node.note = note;
  else delete node.note;
  return changed;
}

const paint = (node, color) => (color ? (node.color = color) : delete node.color);

// Colore un nœud (« » : sans couleur) ; rend faux s'il avait déjà cette couleur.
export function setColor(roots, path, color) {
  const node = nodeAt(roots, path);
  if ((node.color ?? "") === color) return false;
  paint(node, color);
  return true;
}

// --- Refaire une opération sur une autre version de la carte (changée ailleurs entre-temps) : faux si le nœud
// n'est plus là, ou plus le même (son titre a changé) ---

export function repaint(tree, path, text, color) {
  const target = inTree(tree, path);
  if (!target || target.text !== text) return false;
  paint(target, color);
}

export function replayAdded(tree, path, node) {
  const list = path.length === 1 ? tree : inTree(tree, path.slice(0, -1))?.children;
  if (!list) return false;
  const added = Object.fromEntries(Object.entries(node).filter(([key]) => !key.endsWith("_blocks") && key !== "folded"));
  list.splice(Math.min(path.at(-1), list.length), 0, { ...added, children: [] });
}

export function replayEdited(tree, path, before, text, note) {
  const target = inTree(tree, path);
  if (!target || target.text !== before) return false;
  writeText(target, text, note);
}

// --- Branches repliées (préférence d'affichage, gardée dans le navigateur) ---

export function foldedPaths(roots) {
  const paths = [];
  const visit = (node, path) => {
    if (node.folded) paths.push(path.join("."));
    node.children.forEach((child, i) => visit(child, [...path, i]));
  };
  roots.forEach((root, i) => visit(root, [i]));
  return paths;
}

export function restoreFolds(roots, paths) {
  for (const key of paths) {
    const node = inTree(roots, key.split(".").map(Number));
    if (node?.children.length) node.folded = true;
  }
}

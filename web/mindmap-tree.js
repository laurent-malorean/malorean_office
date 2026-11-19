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

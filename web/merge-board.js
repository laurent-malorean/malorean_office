// Fusion de deux versions d'un tableau Kanban faites chacune de leur côté depuis la même base (ici et ailleurs : une IA,
// Obsidian, un autre onglet), carte par carte. Une carte se reconnaît à son titre (et, à titre égal, à son rang).
// Pour chaque carte : changée (contenu ou colonne), ajoutée ou supprimée d'un seul côté, elle prend ce changement.
// Rend null si une même carte a changé des deux côtés différemment (ou modifiée d'un côté, supprimée de l'autre), ou
// si les deux côtés ont changé la liste des colonnes.

export function mergeBoard(base, mine, theirs) {
  const columnTitles = (board) => stable(board.map((column) => column.title));
  const mineReshaped = columnTitles(mine) !== columnTitles(base);
  const theirsReshaped = columnTitles(theirs) !== columnTitles(base);
  if (mineReshaped && theirsReshaped) return null;
  const shape = mineReshaped ? mine : theirs; // les colonnes du résultat

  const [b, m, t] = [base, mine, theirs].map(cardsByKey);
  const placed = new Map(); // clé → { column, card } : où va chaque carte, et dans quel état
  for (const key of new Set([...t.keys(), ...m.keys(), ...b.keys()])) {
    const [was, ours, others] = [b.get(key), m.get(key), t.get(key)];
    const oursChanged = !same(was, ours);
    const othersChanged = !same(was, others);
    if (oursChanged && othersChanged && !same(ours, others)) return null; // la même carte, changée différemment
    const kept = oursChanged ? ours : others;
    if (kept) placed.set(key, kept);
  }
  const titles = new Set(shape.map((column) => column.title));
  if ([...placed.values()].some((p) => !titles.has(p.column))) return null; // sa colonne n'existe plus

  return shape.map((column) => {
    const keysIn = (board) => board.find((c) => c.title === column.title)?.cards.map((card) => keyOf(board, card)) ?? [];
    const [baseKeys, mineKeys, theirsKeys] = [keysIn(base), keysIn(mine), keysIn(theirs)];
    // L'ordre des cartes : celui d'ailleurs, sauf s'il n'a pas changé (alors le nôtre : on a pu les réordonner).
    const order = sameOrder(baseKeys, theirsKeys) ? mineKeys : theirsKeys;
    const other = order === mineKeys ? theirsKeys : mineKeys;
    const lands = (key) => placed.get(key)?.column === column.title;
    const list = order.filter(lands);
    // Les cartes venues de l'autre côté (ajoutées, déplacées là) : après celle qui les précédait de ce côté-là.
    for (const [i, key] of other.entries()) {
      if (!lands(key) || list.includes(key)) continue;
      const before = other.slice(0, i).reverse().find((k) => list.includes(k));
      list.splice(before === undefined ? 0 : list.indexOf(before) + 1, 0, key);
    }
    for (const [key, p] of placed) if (p.column === column.title && !list.includes(key)) list.push(key);
    return { ...column, cards: list.map((key) => placed.get(key).card) };
  });
}

// Chaque carte du tableau : clé (titre, et rang parmi les cartes de même titre) → { column, card }.
function cardsByKey(board) {
  const cards = new Map();
  for (const column of board) for (const card of column.cards) cards.set(keyOf(board, card), { column: column.title, card });
  return cards;
}

function keyOf(board, card) {
  const same = board.flatMap((column) => column.cards).filter((c) => c.title === card.title);
  return `${card.title}\u0000${same.indexOf(card)}`;
}

const same = (a, b) => (!a && !b) || (a && b && a.column === b.column && stable(a.card) === stable(b.card));

// Les cartes communes aux deux listes y sont-elles dans le même ordre ?
function sameOrder(before, after) {
  const common = before.filter((key) => after.includes(key));
  return stable(common) === stable(after.filter((key) => before.includes(key)));
}

// Une valeur en texte, clés triées : deux objets égaux donnent le même texte, quel que soit l'ordre de leurs clés.
function stable(value) {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${stable(value[key])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

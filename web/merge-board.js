// Fusion de deux versions d'un tableau Kanban faites chacune de leur côté depuis la même base (ici et ailleurs : une IA,
// Obsidian, un autre onglet). Colonne par colonne : une colonne changée d'un seul côté prend ce changement. Rend null si
// une même colonne a changé des deux côtés, ou si les deux côtés ont changé la liste des colonnes.

export function mergeBoard(base, mine, theirs) {
  const titles = (columns) => stable(columns.map((column) => column.title));
  const mineMoved = titles(mine) !== titles(base);
  const theirsMoved = titles(theirs) !== titles(base);
  if (mineMoved && theirsMoved) return null;
  // Le côté qui a gardé la liste des colonnes apporte ses colonnes changées à l'autre, retrouvées par leur titre.
  const [into, from] = mineMoved ? [mine, theirs] : [theirs, mine];
  const merged = into.map((column) => ({ ...column }));
  for (const [i, column] of base.entries()) {
    if (stable(from[i]) === stable(column)) continue;
    const at = merged.findIndex((candidate) => candidate.title === column.title);
    if (at === -1 || stable(merged[at]) !== stable(column)) return null;
    merged[at] = from[i];
  }
  return merged;
}

// Une valeur en texte, clés triées : deux objets égaux donnent le même texte, quel que soit l'ordre de leurs clés.
function stable(value) {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${stable(value[key])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

// Les colonnes d'une page : regroupe les blocs entre un repère d'ouverture et un repère de fin, colonne par colonne.
// Chaque bloc garde sa position dans la page ({ block, index }) : on le modifie là où il est.

const isMarker = (block, role) => block.type === "columns" && block.role === role;

// Un élément par bloc ordinaire, ou { columns } pour des colonnes : { start, before, columns: [{ marker, items }], end }.
export function groupColumns(blocks) {
  const items = [];
  for (let index = 0; index < blocks.length; index++) {
    if (!isMarker(blocks[index], "start")) {
      items.push({ block: blocks[index], index });
      continue;
    }
    const group = { start: { block: blocks[index], index }, before: [], columns: [], end: null };
    index++;
    for (; index < blocks.length && !isMarker(blocks[index], "end"); index++) {
      const entry = { block: blocks[index], index };
      if (isMarker(blocks[index], "column")) group.columns.push({ marker: entry, items: [] });
      else (group.columns.at(-1)?.items ?? group.before).push(entry);
    }
    if (index < blocks.length) group.end = { block: blocks[index], index };
    items.push({ columns: group });
  }
  return items;
}

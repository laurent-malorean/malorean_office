// Une opération sur les blocs (insert, replace, delete, move), faite sur une version de la page qui a changé ailleurs
// entre-temps : refaite sur la nouvelle version. Les blocs visés sont retrouvés par leur Markdown, au plus près de
// leur ancienne place. Un bloc remplacé qui a changé ailleurs n'est pas écrasé : le texte saisi est inséré juste avant
// lui (kept). Un bloc à supprimer ou à déplacer qui a changé ailleurs est retrouvé entre ses voisins, s'ils n'ont pas
// changé (changed : à confirmer avant de le supprimer). Rend null quand le bloc n'est plus retrouvé.

export function rebaseEdit(edit, before, after) {
  const { action, position } = edit;
  if (action === "insert") {
    if (position === 0) return { edit, kept: false };
    const anchor = find(after, [before[position - 1]], position - 1);
    return { edit: { ...edit, position: anchor === -1 ? Math.min(position, after.length) : anchor + 1 }, kept: false };
  }
  const count = action === "replace" ? edit.count ?? 1 : 1;
  const found = find(after, before.slice(position, position + count), position);
  if (found !== -1) return { edit: { ...edit, position: found }, kept: false };
  if (action === "replace" && edit.markdown.trim()) {
    const at = Math.min(position, after.length);
    return { edit: { action: "insert", position: at, markdown: edit.markdown }, kept: true };
  }
  const between = action === "delete" || action === "move" ? betweenNeighbours(position, before, after) : -1;
  return between === -1 ? null : { edit: { ...edit, position: between }, kept: false, changed: true };
}

// La place du bloc qui était à position, retrouvé entre ses voisins inchangés (le seul bloc entre eux) ; -1 sinon.
function betweenNeighbours(position, before, after) {
  const previous = position > 0 ? find(after, [before[position - 1]], position - 1) : -1;
  const next = position + 1 < before.length ? find(after, [before[position + 1]], position) : after.length;
  if (position > 0 && previous === -1) return -1;
  if (position + 1 < before.length && next === -1) return -1;
  return next - previous === 2 ? previous + 1 : -1;
}

// La place, dans blocks, de la suite de blocs wanted la plus proche de near ; -1 si elle n'y est pas.
function find(blocks, wanted, near) {
  let best = -1;
  for (let i = 0; i + wanted.length <= blocks.length; i++) {
    if (wanted.every((block, k) => blocks[i + k] === block) && (best === -1 || Math.abs(i - near) < Math.abs(best - near))) best = i;
  }
  return best;
}

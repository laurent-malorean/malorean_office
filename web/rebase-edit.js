// Une opération sur les blocs (insert, replace, delete, move), faite sur une version de la page qui a changé ailleurs
// entre-temps : refaite sur la nouvelle version. Les blocs visés sont retrouvés par leur Markdown, au plus près de
// leur ancienne place. Un bloc remplacé qui a changé ailleurs n'est pas écrasé : le texte saisi est inséré juste avant
// lui (kept). Rend null quand il n'y a plus rien à faire (bloc à supprimer ou à déplacer qui a changé ou disparu).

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
  return null;
}

// La place, dans blocks, de la suite de blocs wanted la plus proche de near ; -1 si elle n'y est pas.
function find(blocks, wanted, near) {
  let best = -1;
  for (let i = 0; i + wanted.length <= blocks.length; i++) {
    if (wanted.every((block, k) => blocks[i + k] === block) && (best === -1 || Math.abs(i - near) < Math.abs(best - near))) best = i;
  }
  return best;
}

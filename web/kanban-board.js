// Kanban : le tableau sans l'écran. columns : les colonnes, chacune avec ses cartes, modifiées sur place.

// Déplace une carte (from : { column, index }) dans la colonne toColumn, avant la carte toIndex (sa place d'origine
// compte comme déjà libérée quand elle descend dans sa colonne). Rend faux si rien ne change.
export function moveCard(columns, from, toColumn, toIndex) {
  let index = toIndex;
  if (from.column === toColumn && from.index < toIndex) index -= 1;
  if (from.column === toColumn && from.index === index) return false;
  const [card] = columns[from.column].cards.splice(from.index, 1);
  columns[toColumn].cards.splice(index, 0, card);
  return true;
}

// Déplace la colonne from avant la colonne to. Rend faux si rien ne change.
export function moveColumn(columns, from, to) {
  const target = to > from ? to - 1 : to;
  if (target === from) return false;
  const [column] = columns.splice(from, 1);
  columns.splice(target, 0, column);
  return true;
}

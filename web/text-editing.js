// Manipulations du Markdown d'un bloc en cours de saisie : niveaux de liste et mise en forme.
// Chaque fonction reçoit { value, start, end } (texte et sélection) et rend le même objet modifié, ou null.

const LIST_LINE = /^(\s*)([-*+]|\d+[.)])(\s|$)/;

function lineStarts(value) {
  const starts = [0];
  for (let i = 0; i < value.length; i++) if (value[i] === "\n") starts.push(i + 1);
  return starts;
}

const indentOf = (line) => line.length - line.trimStart().length;

// Largeur du marqueur suivi de son espace (« - » : 2, « 1. » : 3) : décalage d'un sous-élément.
export function markerWidth(line) {
  const match = line.match(LIST_LINE);
  return match ? match[2].length + 1 : 0;
}

export function isListLine(line) {
  return LIST_LINE.test(line);
}

export function currentLine({ value, start }) {
  return value.slice(0, start).split("\n").length - 1;
}

// Décale une ligne et ses sous-éléments (les lignes suivantes plus indentées qu'elle).
function shift({ value, start, end }, index, delta) {
  const lines = value.split("\n");
  const base = indentOf(lines[index]);
  let last = index;
  while (last + 1 < lines.length && (lines[last + 1].trim() === "" || indentOf(lines[last + 1]) > base)) last++;
  const starts = lineStarts(value);
  const caretColumn = start - starts[index];
  for (let i = index; i <= last; i++) {
    if (!lines[i].trim()) continue;
    lines[i] = delta > 0 ? " ".repeat(delta) + lines[i] : lines[i].slice(Math.min(-delta, indentOf(lines[i])));
  }
  const newValue = lines.join("\n");
  const caret = lineStarts(newValue)[index] + Math.max(0, caretColumn + delta);
  return { value: newValue, start: caret, end: caret + (end - start) };
}

/** Tab : la ligne devient un sous-élément de l'élément qui la précède au même niveau. */
export function indent(state, index) {
  const lines = state.value.split("\n");
  if (index === 0 || !isListLine(lines[index])) return null;
  const own = indentOf(lines[index]);
  for (let i = index - 1; i >= 0; i--) {
    if (!isListLine(lines[i])) continue;
    const other = indentOf(lines[i]);
    if (other < own) return null; // déjà sous son parent : pas d'élément frère au-dessus
    if (other === own) return shift(state, index, markerWidth(lines[i]));
  }
  return null;
}

/** Maj+Tab : la ligne remonte au niveau de son parent. */
export function outdent(state, index) {
  const lines = state.value.split("\n");
  const own = indentOf(lines[index]);
  if (!own || !isListLine(lines[index])) return null;
  for (let i = index - 1; i >= 0; i--) {
    if (isListLine(lines[i]) && indentOf(lines[i]) < own) return shift(state, index, indentOf(lines[i]) - own);
  }
  return shift(state, index, -own);
}

/** Décale tout le texte (pour l'imbriquer sous le bloc précédent). */
export function indentAll(value, width) {
  return value
    .split("\n")
    .map((line) => (line.trim() ? " ".repeat(width) + line : line))
    .join("\n");
}

/** ⌘B, ⌘I : entoure la sélection du marqueur, ou le retire s'il y est déjà. */
export function toggleWrap({ value, start, end }, marker) {
  const m = marker.length;
  const outside = value.slice(start - m, start) === marker && value.slice(end, end + m) === marker;
  // « * » ne doit pas défaire un « ** » (gras).
  const partOfBold = marker === "*" && (value[start - m - 1] === "*" || value[end + m] === "*");
  if (outside && !partOfBold) {
    return { value: value.slice(0, start - m) + value.slice(start, end) + value.slice(end + m), start: start - m, end: end - m };
  }
  const selected = value.slice(start, end);
  return { value: value.slice(0, start) + marker + selected + marker + value.slice(end), start: start + m, end: end + m };
}

/** ⌘K : fait de la sélection un lien ; l'adresse « url » est sélectionnée pour être remplacée. */
export function makeLink({ value, start, end }) {
  const text = value.slice(start, end) || "texte";
  const before = value.slice(0, start) + `[${text}](`;
  return { value: `${before}url)${value.slice(end)}`, start: before.length, end: before.length + 3 };
}

// Une adresse internet collée seule devient un lien : « <adresse> », ou « [texte](adresse) » sur un texte sélectionné.
// null : le texte se colle tel quel (pas une adresse seule ; dans du code ; là où un lien s'écrit déjà).
const WEB_ADDRESS = /^https?:\/\/[^\s<>]+$/i;

export function pastedLink({ value, start, end }, pasted) {
  const url = pasted.trim();
  const before = value.slice(0, start);
  const inCode = (before.match(/```/g) ?? []).length % 2 === 1 || (before.split("\n").pop().match(/`/g) ?? []).length % 2 === 1;
  if (!WEB_ADDRESS.test(url) || inCode || /(\]\(|<)$/.test(before)) return null;
  const text = value.slice(start, end);
  const link = text ? `[${text}](${url})` : `<${url}>`;
  return { value: before + link + value.slice(end), start: start + link.length, end: start + link.length };
}

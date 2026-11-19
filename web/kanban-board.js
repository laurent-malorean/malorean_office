// Le modèle d'une action du CRM, sans l'écran : ses tags, ses checklists et ses commentaires, modifiés sur place.

import { plain } from "./text-search.js";

// --- Tags : des mots courts, plusieurs par carte (la casse ne compte pas) ---

// Ajoute un tag à la carte ; refusé (false) s'il est vide, déjà là, ou contient une virgule (elle sépare les tags dans le fichier).
export function addTag(card, name) {
  const tag = name.trim().replace(/\s+/g, " ");
  if (!tag || /[,<>]/.test(tag) || (card.tags ?? []).some((t) => plain(t) === plain(tag))) return false;
  card.tags = [...(card.tags ?? []), tag];
  return true;
}

export function removeTag(card, name) {
  card.tags = (card.tags ?? []).filter((t) => plain(t) !== plain(name));
}

// Les tags de cartes (ou d'actions du CRM) : chacun une fois (la première graphie rencontrée), par ordre alphabétique.
export function tagsOf(cards) {
  const names = new Map();
  for (const card of cards) for (const tag of card.tags ?? []) if (!names.has(plain(tag))) names.set(plain(tag), tag);
  return [...names.values()].sort((a, b) => a.localeCompare(b, "fr"));
}

// La couleur d'un tag, tirée de son nom : la même à chaque affichage, quelle que soit la casse. colors : celles du wiki.
export function tagColor(name, colors) {
  if (!colors.length) return "";
  const hash = [...plain(name)].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) >>> 0, 7);
  return colors[hash % colors.length];
}

// --- Checklists ---

export function addChecklist(card, name) {
  card.checklists.push({ name, items: [] });
}

export function renameChecklist(card, k, name) {
  card.checklists[k].name = name;
}

export function deleteChecklist(card, k) {
  card.checklists.splice(k, 1);
}

export function addItem(card, k, text) {
  card.checklists[k].items.push({ text, done: false });
}

export function setDone(card, k, n, done) {
  card.checklists[k].items[n].done = done;
}

export function deleteItem(card, k, n) {
  card.checklists[k].items.splice(n, 1);
}

// L'avancement d'une checklist : éléments cochés, éléments, et le pourcentage.
export function progress(checklist) {
  const done = checklist.items.filter((item) => item.done).length;
  const total = checklist.items.length;
  return { done, total, percent: total ? Math.round((100 * done) / total) : 0 };
}

// L'avancement de toutes les checklists d'une carte (repère sur la carte fermée).
export function cardProgress(card) {
  return card.checklists.map(progress).reduce((sum, p) => ({ done: sum.done + p.done, total: sum.total + p.total }), { done: 0, total: 0 });
}

// --- Commentaires (signés et datés à nouveau par le wiki à l'enregistrement) ---

export function addComment(card, author, date, text) {
  if (!text.trim()) return false;
  card.comments.push({ author, date, text: text.trim() });
  return true;
}

export function editComment(card, n, text) {
  if (!text.trim()) return false;
  card.comments[n].text = text.trim();
  return true;
}

export function deleteComment(card, n) {
  card.comments.splice(n, 1);
}

// Kanban : le tableau sans l'écran (modèle). columns : les colonnes, chacune avec ses cartes, modifiées sur place.

import { dueFlag } from "./due.js";
import { plain } from "./text-search.js";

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

// --- Colonnes ---

export function addColumn(columns, title) {
  columns.push({ title, cards: [] });
}

// Rend faux si le titre ne change pas (vide, ou le même).
export function renameColumn(columns, i, title) {
  const text = title.trim();
  if (!text || text === columns[i].title) return false;
  columns[i].title = text;
  return true;
}

export function deleteColumn(columns, i) {
  columns.splice(i, 1);
}

// --- Cartes ---

export function addCard(columns, i, title) {
  columns[i].cards.push({ title, description: "", checklists: [], comments: [], color: "", due: "", tags: [] });
}

export function deleteCard(columns, i, j) {
  columns[i].cards.splice(j, 1);
}

export function renameCard(card, title) {
  const text = title.trim();
  if (!text || text === card.title) return false;
  card.title = text;
  return true;
}

export function setColor(card, color) {
  card.color = color;
}

// Les cartes montrées : celles qui contiennent le mot cherché (titre, description, sans compter majuscules ni accents) ET
// portent au moins un des tags cochés ; sans mot ni tag coché, toutes.
export function cardMatches(card, query, tags = new Set()) {
  const wanted = plain(query).trim();
  const inText = !wanted || plain(`${card.title} ${card.description ?? ""}`).includes(wanted);
  const ticked = new Set([...tags].map(plain));
  return inText && (ticked.size === 0 || (card.tags ?? []).some((tag) => ticked.has(plain(tag))));
}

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

// Les tags du tableau.
export const boardTags = (columns) => tagsOf(columns.flatMap((column) => column.cards));

// Un tag qui n'existe plus sur aucune carte n'est plus coché.
export function keptTags(selected, columns) {
  const existing = new Set(boardTags(columns).map(plain));
  return new Set([...selected].filter((tag) => existing.has(plain(tag))));
}

// La couleur d'un tag, tirée de son nom : la même à chaque affichage, quelle que soit la casse. colors : celles du wiki.
export function tagColor(name, colors) {
  if (!colors.length) return "";
  const hash = [...plain(name)].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) >>> 0, 7);
  return colors[hash % colors.length];
}

// L'échéance : un jour « AAAA-MM-JJ », ou rien pour l'ôter ; autre chose est refusé (rend false).
export function setDue(card, day) {
  if (day && !/^\d{4}-\d{2}-\d{2}$/.test(day)) return false;
  card.due = day;
  return true;
}

// La pastille de l'échéance d'une carte de la colonne i : les cartes de la dernière colonne sont faites, jamais en retard.
export const cardDue = (columns, i, card, day) => dueFlag(card.due ?? "", day, i === columns.length - 1);

export function setDescription(card, markdown) {
  card.description = markdown.trim();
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

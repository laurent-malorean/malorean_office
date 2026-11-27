// Éditeur de blocs : les règles de la saisie, sans écran (testées sans navigateur). Le menu « / », le choix d'une
// page à lier, la suite d'une liste, une puce rangée sous la précédente, les cases à cocher, le glisser-déposer.

import { config } from "./config.js";
import { month } from "./dates.js";
import { plain } from "./text-search.js";
import { indentAll, isListLine, markerWidth } from "./text-editing.js";

const LIST_MARKER = /^(\s*)([-*+] \[[ xX]\] |[-*+] |\d+[.)] )/;
const ONLY_MARKER = /^\s*([-*+] \[[ xX]\]|[-*+]|\d+[.)])\s*$/;
const PAGE_COMMAND = /^\/page\s+(.+)$/s;
const SLASH = /^\/([^\n]*)$/;
// « [[ » ou « @ » (en début de mot) suivis du début d'un titre : choisir une page à lier.
const LINK_TRIGGER = /(\[\[|(?<=^|\s)@)([^[\]\n@]{0,40})$/;
// Une ligne vide est un bloc qui ne contient qu'un espace insécable (le Markdown ignore les lignes blanches).
export const EMPTY_LINE = "&nbsp;";

// Menu « / » : ce qu'on peut insérer au début d'un bloc, comme dans Notion.
// template : Markdown mis dans le bloc ; caret : position du curseur (fin par défaut).
const BLOCK_COMMANDS = [
  { icon: "¶", label: "Texte", keys: "paragraphe", template: "" },
  { icon: "📄", label: "Page", keys: "sous-page enfant nouvelle", page: "page" },
  { icon: "🧠", label: "MindMapping", keys: "carte mentale mind map mindmap", page: "mindmap" },
  { icon: "🗓", label: "Planning mensuel", keys: "task_monthly task mois semaines planning", page: "monthly" },
  { icon: "👥", label: "CRM", keys: "crm clients contacts personnes prospects actions", page: "crm" },
  { icon: "📎", label: "Pièce jointe", keys: "fichier image document attachment upload", attach: true },
  { icon: "📑", label: "PDF depuis une adresse", keys: "pdf import adresse url source lien", importPdf: true },
  { icon: "H1", label: "Titre 1", keys: "heading h1", template: "# " },
  { icon: "H2", label: "Titre 2", keys: "heading h2", template: "## " },
  { icon: "H3", label: "Titre 3", keys: "heading h3", template: "### " },
  { icon: "•", label: "Puce", keys: "liste bullet", template: "- " },
  { icon: "1.", label: "Liste numérotée", keys: "numero ordonnee", template: "1. " },
  { icon: "☑", label: "Case à cocher", keys: "tache todo", template: "- [ ] " },
  { icon: "❝", label: "Citation", keys: "quote", template: "> " },
  { icon: "</>", label: "Bloc de code", keys: "code", template: "```\n\n```", caret: 4 },
  { icon: "—", label: "Séparateur", keys: "ligne divider hr", template: "---", immediate: true },
];

// Le mois à venir (« AAAA-MM »), proposé par défaut pour un planning mensuel.
export function nextMonth(now = new Date()) {
  return month(new Date(now.getFullYear(), now.getMonth() + 1, 1));
}

// Les types de callout viennent du serveur (config.js) ; leur libellé et leur icône (ceux d'Obsidian) sont ici, dans
// l'ordre du menu. Un type inconnu de cette liste garde son nom.
const CALLOUT_LOOKS = {
  note: ["Note", "✎"],
  tip: ["Astuce", "✦"],
  info: ["Info", "ℹ"],
  success: ["Succès", "✓"],
  question: ["Question", "?"],
  warning: ["Avertissement", "⚠"],
  danger: ["Danger", "⚡"],
  failure: ["Échec", "✕"],
  bug: ["Bug", "🐞"],
  example: ["Exemple", "☷"],
  quote: ["Citation", "❝"],
  abstract: ["Résumé", "☰"],
  todo: ["À faire", "☑"],
};

// Les commandes du menu « / » : les blocs, puis un choix par type de callout (couleur et icône d'Obsidian).
export function slashCommands() {
  const kinds = config.calloutKinds;
  const ordered = [...Object.keys(CALLOUT_LOOKS).filter((kind) => kinds.includes(kind)), ...kinds.filter((kind) => !(kind in CALLOUT_LOOKS))];
  return [
    ...BLOCK_COMMANDS,
    ...ordered.map((kind) => {
      const [label, icon] = CALLOUT_LOOKS[kind] ?? [kind, "•"];
      return { icon, label: `Callout ${label}`, keys: `encadre ${kind}`, template: `> [!${kind}]\n> ` };
    }),
  ];
}

// La saisie « /texte » : le texte cherché dans le menu, ou null.
export function slashQuery(value) {
  return value.match(SLASH)?.[1] ?? null;
}

export function matchingCommands(query) {
  const words = plain(query).split(/\s+/).filter(Boolean);
  return slashCommands().filter((c) => words.every((w) => plain(`${c.label} ${c.keys}`).includes(w)));
}

// Le texte avant le curseur finit par « [[début » ou « @début » : { start, text, query }, ou null.
export function linkQuery(before) {
  const match = before.match(LINK_TRIGGER);
  return match ? { start: before.length - match[0].length, text: match[0], query: match[2] } : null;
}

// « /page Titre » : le titre de la page à créer, ou null.
export function pageCommand(value) {
  return value.trim().match(PAGE_COMMAND)?.[1].trim() ?? null;
}

export const isListStart = (value) => LIST_MARKER.test(value);
export const isEmptyListItem = (value) => ONLY_MARKER.test(value);
export const isCode = (value) => value.startsWith("```") || value.startsWith("    ");
// Un tableau de texte : une ligne d'en-tête, puis la ligne de tirets (|---|:---:|).
export const isTable = (value) => /^[^\n]*\|[^\n]*\n\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*(\n|$)/.test(value);

// Après Entrée sur un élément de liste : le début du suivant (même marqueur, case décochée, numéro 1), sinon « ».
export function continuation(value) {
  const marker = value.match(LIST_MARKER);
  return marker && !ONLY_MARKER.test(value) ? marker[0].replace(/\[[xX]\]/, "[ ]").replace(/\d+/, "1") : "";
}

// Tab sur la première ligne d'une puce : le Markdown du bloc précédent avec elle en sous-élément, ou null.
export function underPrevious(previous, value) {
  if (previous === undefined || !isListLine(previous) || !isListLine(value)) return null;
  return `${previous}\n${indentAll(value, markerWidth(previous))}`;
}

export function toggleCheckbox(markdown, checked) {
  return markdown.replace(/^(\s*[-*+] )\[[ xX]\]/, (_, start) => `${start}[${checked ? "x" : " "}]`);
}

// Ce qui est enregistré : un « / » seul (menu ouvert puis abandonné) ne crée pas de bloc.
export const toSave = (value) => (value.trim() === "/" ? "" : value);
// Ce qui s'affiche dans la saisie : une ligne vide s'ouvre vide, une case vide s'ouvre avec son espace (le texte vient après).
export const shownFor = (markdown) => (markdown === EMPTY_LINE ? "" : markdown.replace(/^(\s*[-*+] \[[ xX]\])$/, "$1 "));

// Un bloc lâché avant le bloc dropAt : son déplacement (une fois retiré, la place d'en dessous remonte d'un cran).
export function dropOffset(dragged, dropAt) {
  return (dropAt > dragged ? dropAt - 1 : dropAt) - dragged;
}

// Après l'enregistrement d'un bloc (inséré ou remplacé), la position du bloc suivant : un bloc peut devenir
// plusieurs blocs, ou disparaître.
export function nextPosition(position, insert, before, after) {
  return position + Math.max(0, after - before + (insert ? 0 : 1));
}

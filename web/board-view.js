// Un tableau de colonnes de cartes, partagé par le Kanban et « Ma semaine » du CRM : la carte qu'on glisse, la liste de
// cartes d'une colonne où on la lâche, la place où elle tombe. Ce que devient une carte lâchée est l'affaire de l'écran
// (le Kanban change le statut de l'action, « Ma semaine » sa date).

import { cardProgress } from "./kanban-board.js";
import { el } from "./dom.js";

// Une carte qu'on peut glisser (et ouvrir au clic ou avec Entrée). onDragStart : la retenir comme carte glissée ;
// draggable faux : on ne la glisse pas (une recherche cache d'autres cartes : la place où la lâcher serait fausse).
export function cardTile({ className, children, label, onOpen, onDragStart, draggable = true }) {
  const tile = el("article", { class: className, draggable: String(draggable), tabindex: "0" }, children);
  tile.addEventListener("click", onOpen);
  tile.addEventListener("keydown", (event) => event.key === "Enter" && onOpen());
  tile.addEventListener("dragstart", (event) => {
    onDragStart();
    event.dataTransfer.setData("text/plain", label);
    event.dataTransfer.effectAllowed = "move";
    tile.classList.add("dragging");
  });
  tile.addEventListener("dragend", () => tile.classList.remove("dragging"));
  return tile;
}

// La pastille d'une échéance (voir dueFlag, due.js) : rouge en retard, ambre aujourd'hui, discrète sinon. where : la classe
// de l'écran qui la pose (sa mise en page).
export const duePill = (flag, where) => el("span", { class: `due-pill ${flag.kind} ${where}`, title: "Échéance" }, [flag.text]);

// Les repères d'une carte fermée : l'échéance (due : sa pastille), une description (≡),
// l'avancement des checklists (« 1/3 ») et le nombre de commentaires. item : une carte ou une action ; what : « carte » ou
// « action ». Rend la ligne de repères, ou rien sans aucun.
export function cardBadges(item, { what, due = null }) {
  const { done, total } = cardProgress({ checklists: item.checklists ?? [] });
  const comments = item.comments?.length ?? 0;
  const notes = item.notes?.length ?? 0;
  const marks = [
    due,
    item.description ? el("span", { class: "kanban-badge kanban-badge-description", title: `Cette ${what} a une description` }, ["≡"]) : null,
    total ? el("span", { class: `kanban-badge kanban-badge-checklist${done === total ? " complete" : ""}`, title: "Checklists" }, [`${done}/${total}`]) : null,
    comments ? el("span", { class: "kanban-badge kanban-badge-comments", title: "Commentaires" }, [String(comments)]) : null,
    notes ? el("span", { class: "kanban-badge kanban-badge-notes", title: "Notes liées" }, [`⧉ ${notes}`]) : null,
  ].filter(Boolean);
  return marks.length ? [el("div", { class: "kanban-badges" }, marks)] : [];
}

// La liste de cartes d'une colonne. accepts() : une carte est-elle glissée ? onDrop(place) : elle est lâchée ici, à
// cette place parmi les cartes de la colonne.
export function cardList(tiles, { accepts, onDrop }) {
  const cards = el("div", { class: "kanban-cards" }, tiles);
  cards.addEventListener("dragover", (event) => {
    if (!accepts()) return;
    event.preventDefault();
    event.stopPropagation();
  });
  cards.addEventListener("drop", (event) => {
    if (!accepts()) return;
    event.preventDefault();
    event.stopPropagation();
    onDrop(insertionIndex(cards, ".kanban-card", event.clientY, "y"));
  });
  return cards;
}

// Une colonne : son en-tête, la liste de ses cartes (où l'on lâche une carte, à sa place), puis son pied (ajouter une carte,
// « voir tout »). Toute la colonne reçoit une carte lâchée (en-tête, pied, colonne vide) : hors de la liste, elle va en dernier
// (onDrop(Infinity)). Les cartes lâchées sur la liste sont prises par cardList, qui arrête l'événement.
export function boardColumn({ header, tiles, footer = [], accepts, onDrop, className = "", attributes = {} }) {
  const section = el("section", { class: `kanban-column${className ? ` ${className}` : ""}`, ...attributes }, [header, cardList(tiles, { accepts, onDrop }), ...footer]);
  section.addEventListener("dragover", (event) => accepts() && event.preventDefault());
  section.addEventListener("drop", (event) => {
    if (!accepts()) return;
    event.preventDefault();
    onDrop(Infinity);
  });
  return section;
}

// La place où déposer : avant le premier élément dont le milieu est après le pointeur.
export function insertionIndex(parent, selector, position, axis) {
  const items = [...parent.querySelectorAll(`:scope > ${selector}`)].filter((item) => !item.classList.contains("dragging"));
  const index = items.findIndex((item) => {
    const box = item.getBoundingClientRect();
    return axis === "y" ? position < box.top + box.height / 2 : position < box.left + box.width / 2;
  });
  return index < 0 ? items.length : index;
}

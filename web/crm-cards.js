// CRM : ce que les écrans du CRM dessinent de la même façon, la carte d'une action, ses pastilles d'urgence, le bouton
// qui déplie. Rien ici ne garde d'état.

import { cardBadges, cardTile, duePill } from "./board-view.js";
import { directionLabel, isOpen, lateCount, personsLine, urgencyOf } from "./crm-model.js";
import { dueFlag } from "./due.js";
import { projectTag } from "./crm-parts.js";
import { el } from "./dom.js";
import { projectColor } from "./crm-colors.js";
import { tagChip } from "./kanban-view.js";

export const plural = (n, word) => `${n} ${word}${n > 1 ? "s" : ""}`;

// Une action en retard porte une pastille rouge à la place de sa date ; celle du jour, une pastille orange. Son sens
// (IN, OUT) suit la date et colore son bord ; sans sens, rien.
// projects : ceux du CRM ; open(a) : l'ouvrir ; onDragStart(a) : on commence à la glisser.
export function actionCard(a, day, { projects, open, onDragStart }) {
  const project = projects.find((p) => p.id === a.project_id);
  const flag = dueFlag(a.date, day, !isOpen(a.status));
  const when = flag.kind === "later" ? a.date : duePill(flag, "crm-card-badge"); // en retard ou pour aujourd'hui : une pastille à la place de la date
  const tile = cardTile({
    className: `kanban-card crm-card${a.direction ? ` ${a.direction.toLowerCase()}` : ""}${flag.kind === "later" ? "" : ` ${flag.kind}`}`,
    children: [
      el("div", { class: "crm-card-date" }, [when, ...(a.direction ? [` · ${directionLabel(a.direction)}`] : [])]),
      el("div", { class: "kanban-card-title crm-card-title" }, [a.title]),
      el("div", { class: "crm-card-persons" }, personsLine(a).map((line) => el("div", { class: "crm-card-person" }, [line]))), // sans personne : la zone garde sa hauteur
      ...(project ? [projectTag(project)] : []),
      ...(a.tags?.length ? [el("div", { class: "kanban-tags" }, a.tags.map((name) => tagChip(name)))] : []),
      ...cardBadges(a, { what: "action" }),
    ],
    label: a.title,
    onOpen: () => open(a),
    onDragStart: () => onDragStart(a),
  });
  if (a.color) { // sa couleur : toute la carte en prend la teinte
    tile.dataset.color = a.color;
    tile.style.setProperty("--action-color", projectColor(a.color));
  }
  return tile;
}

// Le nombre d'actions en retard d'une colonne, en rouge à côté de son nombre de cartes ; rien s'il n'y en a pas.
export function lateInColumn(cards, day) {
  const late = lateCount(cards, day);
  return late ? [el("span", { class: "crm-late-count", title: `${late} en retard`, "aria-label": `${late} en retard` }, [String(late)])] : [];
}

// En rouge combien d'actions en retard, en ambre combien à faire aujourd'hui ; rien s'il n'y en a pas.
export function urgencyPills(actions, day) {
  const { late, today: due } = urgencyOf(actions, day);
  return el("span", { class: "crm-urgencies" }, [
    ...(late ? [el("span", { class: "crm-urgency late" }, [`${late} en retard`])] : []),
    ...(due ? [el("span", { class: "crm-urgency today" }, [`${due} aujourd'hui`])] : []),
  ]);
}

export const unfoldButton = (isUnfolded, title, onclick) =>
  el("button", { type: "button", class: "crm-unfold", "aria-expanded": String(isUnfolded), "aria-label": `${isUnfolded ? "Replier" : "Déplier"} ${title}`, onclick }, [isUnfolded ? "▾" : "▸"]);

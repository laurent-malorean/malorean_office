// CRM : ce que les écrans du CRM dessinent de la même façon, la carte d'une action, ses pastilles d'urgence, le bouton
// qui déplie. Rien ici ne garde d'état.

import { cardTile } from "./board-view.js";
import { cardProgress } from "./kanban-board.js";
import { isDueToday, lateCount, lateDays, urgencyOf } from "./crm-model.js";
import { lateLabel } from "./due.js";
import { projectTag } from "./crm-parts.js";
import { el } from "./dom.js";

export const plural = (n, word) => `${n} ${word}${n > 1 ? "s" : ""}`;

// Une action en retard porte une pastille rouge à la place de sa date ; celle du jour, une pastille orange.
// projects : ceux du CRM ; open(a) : l'ouvrir ; onDragStart(a) : on commence à la glisser.
// Les repères d'une action sur sa carte, comme sur une carte de Kanban : une description, l'avancement de ses checklists
// (« 1/2 »), le nombre de ses commentaires ; rien sans aucun des trois.
function badges(a) {
  const { done, total } = cardProgress({ checklists: a.checklists ?? [] });
  const comments = a.comments?.length ?? 0;
  const marks = [
    a.description ? el("span", { class: "kanban-badge kanban-badge-description", title: "Cette action a une description" }, ["≡"]) : null,
    total ? el("span", { class: `kanban-badge kanban-badge-checklist${done === total ? " complete" : ""}`, title: "Checklists" }, [`${done}/${total}`]) : null,
    comments ? el("span", { class: "kanban-badge kanban-badge-comments", title: "Commentaires" }, [String(comments)]) : null,
  ].filter(Boolean);
  return marks.length ? [el("div", { class: "kanban-badges" }, marks)] : [];
}

export function actionCard(a, day, { projects, open, onDragStart }) {
  const project = projects.find((p) => p.id === a.project_id);
  const late = lateDays(a, day);
  const due = isDueToday(a, day);
  const when = late
    ? el("span", { class: "crm-card-badge late" }, [lateLabel(late)])
    : due
      ? el("span", { class: "crm-card-badge today" }, ["À faire aujourd'hui"])
      : a.date;
  return cardTile({
    className: `kanban-card crm-card ${a.direction.toLowerCase()}${late ? " late" : ""}${due ? " today" : ""}`,
    children: [
      el("div", { class: "crm-card-date" }, [when, ` · ${a.direction === "IN" ? "← IN" : "OUT →"}`]),
      el("div", { class: "kanban-card-title crm-card-title" }, [a.title]),
      el("div", { class: "crm-card-person" }, [`${a.person?.title ?? "?"} · ${a.company || "NODATA"}`]),
      ...(project ? [projectTag(project)] : []),
      ...badges(a),
    ],
    label: a.title,
    onOpen: () => open(a),
    onDragStart: () => onDragStart(a),
  });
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

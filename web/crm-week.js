// CRM : l'onglet « Ma semaine ». Les actions en cours rangées par jour, du lundi au dimanche (les sept toujours là), avec
// une colonne « En retard » à gauche (les actions d'avant le lundi affiché). Les cartes sont celles du Kanban.

import { cardList } from "./board-view.js";
import { addDays, weekColumns, weekStart } from "./crm-model.js";
import { el } from "./dom.js";

const dayLabel = (day) => new Date(`${day}T12:00:00Z`).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "short", timeZone: "UTC" });
const shortDay = (day) => new Date(`${day}T12:00:00Z`).toLocaleDateString("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" });

// card(a) : la carte d'une action ; accepts() : une carte est-elle en train d'être glissée ; onDrop(jour) : la déposer sur ce
// jour ; onAdd(jour) : ajouter une action ce jour-là.
export function weekPanel({ card, accepts, onDrop, onAdd }) {
  const nav = el("div", { class: "crm-week-nav" });
  const columns = el("div", { class: "kanban crm-week" });
  let monday = null;
  let last = null; // { actions, day } : de quoi redessiner en changeant de semaine

  const go = (to) => ((monday = to), draw());

  function column(key, cards, day) {
    const isLate = key === "late";
    const header = el("div", { class: "kanban-column-header" }, [
      el("h2", { class: "kanban-column-title crm-week-title" }, [isLate ? "En retard" : dayLabel(key)]),
      el("span", { class: "kanban-count" }, [String(cards.length)]),
    ]);
    const list = cardList(cards.map(card), { accepts: () => !isLate && accepts(), onDrop: () => onDrop(key) });
    return el("section", { class: `kanban-column crm-week-column${isLate ? " late" : ""}${key === day ? " today" : ""}`, "data-day": isLate ? "" : key }, [
      header,
      list,
      ...(isLate ? [] : [el("button", { type: "button", class: "kanban-add-card", "aria-label": "Ajouter une action", onclick: () => onAdd(key) }, ["+ Ajouter une action"])]),
    ]);
  }

  function draw() {
    if (!last) return;
    const { actions, day } = last;
    monday ??= weekStart(day);
    nav.replaceChildren(
      el("button", { type: "button", class: "button", "aria-label": "Semaine précédente", onclick: () => go(addDays(monday, -7)) }, ["‹"]),
      el("button", { type: "button", class: "button", "aria-label": "Semaine suivante", onclick: () => go(addDays(monday, 7)) }, ["›"]),
      el("button", { type: "button", class: "button", onclick: () => go(weekStart(day)) }, ["Aujourd'hui"]),
      el("span", { class: "crm-week-range" }, [`Semaine du ${shortDay(monday)} au ${shortDay(addDays(monday, 6))}`]),
    );
    columns.replaceChildren(...weekColumns(actions, monday).map(({ key, cards }) => column(key, cards, day)));
  }

  return { el: el("div", { class: "crm-week-host" }, [nav, columns]), render: (actions, day) => ((last = { actions, day }), draw()) };
}

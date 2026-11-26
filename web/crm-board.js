// CRM : le Kanban des actions (une colonne par statut ; une action lâchée dans une autre colonne en prend le statut), la
// page d'un statut terminé (« Voir tout »), et ce qui se fait depuis une colonne ou un jour de « Ma semaine » : lâcher une
// carte, ajouter une action.

import { pageUrl } from "./api-client.js";
import { boardColumn } from "./board-view.js";
import { actionCard, lateInColumn, plural } from "./crm-cards.js";
import { actionTags, allOfStatus, boardColumns, FIRST_OPEN_STATUS, initialStatus, projectForNewAction } from "./crm-model.js";
import { today } from "./dates.js";
import { actionBody, actionItems, openActionDialog, send } from "./crm-parts.js";
import { el } from "./dom.js";
import { cardDrops } from "./crm-drops.js";
import { quickAdd } from "./crm-quick-add.js";
import { stepControls } from "./crm-steps.js";

// La page d'un statut terminé : toutes ses actions (celles des filtres), la plus récente d'abord, et « ← Kanban » pour revenir.
function statusPage({ filters, openAction, show, crm }) {
  const page = el("div", { class: "crm-status-page" });
  let shown = null;

  function render() {
    if (!shown) return;
    const actions = allOfStatus(filters.shown(), shown);
    page.replaceChildren(
      el("div", { class: "crm-status-head" }, [
        el("button", { type: "button", class: "crm-status-back", onclick: () => show("kanban") }, ["← Kanban"]),
        el("h2", {}, [`${shown} · ${plural(actions.length, "action")}`]),
      ]),
      actionItems(actions, openAction, "Aucune action.", { withPerson: true, projects: crm().projects }),
    );
  }

  return { el: page, render, open: (status) => ((shown = status), render(), show("status")) };
}

// Crée l'action d'une ligne d'ajout rapide : sans sens, date du jour, statut de la colonne, projet filtré s'il n'y en a qu'un ;
// sans personne, l'action est celle du CRM lui-même.
const quickCreate = ({ api, workspace, filters, reload, crm }) => (status, title, personId) =>
  send(() => api(pageUrl(workspace, "crm-actions", crm().id), { method: "POST", body: actionBody({
    direction: "", status: initialStatus("", status), date: today(), title, channel: "", description: "", project_id: projectForNewAction(filters.selected()),
    persons: personId ? [{ id: personId }] : [],
  }) }), null, reload);

// crm() : le CRM lu ; filters : les filtres ; show(onglet) : change d'onglet ; reload() : relit l'écran.
export function boardPanel({ workspace, api, reload, openAction, dialog, filters, crm, show }) {
  const board = el("div", { class: "kanban crm-board", role: "region", "aria-label": "Kanban des actions" });
  const statuses = statusPage({ filters, openAction, show, crm });
  const steps = stepControls({ api, workspace, board, crm, reload, redraw: () => renderBoard() });
  const drops = cardDrops({ api, workspace, reload, filters, crm });
  const card = (a, day = today()) => actionCard(a, day, { projects: crm().projects, open: openAction, onDragStart: drops.start });
  const quick = quickAdd({ people: () => crm().people, redraw: () => renderBoard(), create: quickCreate({ api, workspace, filters, reload, crm }),
    details: (status, preset) => newAction(status, today(), preset) });

  function column({ status, cards, total }, day) {
    const header = steps.header(status, total, lateInColumn(cards, day));
    const more = total > cards.length ? [el("button", { type: "button", class: "kanban-more", onclick: () => statuses.open(status) }, [`Voir tout (${total})`])] : [];
    const section = boardColumn({ header, tiles: cards.map((a) => card(a, day)), footer: [...more, quick.footer(status)], accepts: drops.isDragging, onDrop: (place) => drops.drop("status", status, status, place) });
    return steps.receive(section, status);
  }

  function renderBoard() {
    const day = today();
    board.replaceChildren(...steps.withAdd(boardColumns(filters.shown(), crm().statuses).map((c) => column(c, day))));
  }

  // Une nouvelle action, sans sens, depuis une colonne (à son statut, sauf une action IN qui naît en TODO) ou un jour (date
  // donnée, TODO), pour une personne choisie dans la fenêtre.
  function newAction(status, date = today(), preset = {}) {
    const first = crm().people.find((p) => p.id === preset.personId);
    const a = { id: null, persons: first ? [{ id: first.id, title: first.title, company: first.company || "NODATA" }] : [], direction: "", status: initialStatus("", status), date, title: preset.title ?? "", channel: "", description: "", project_id: projectForNewAction(filters.selected()) };
    openActionDialog(dialog, a, {
      statuses: crm().statuses, channels: crm().channels, workspace, people: crm().people, projects: crm().projects, tags: actionTags(crm().actions), columnStatus: status,
      save: (body) => send(() => api(pageUrl(workspace, "crm-actions", crm().id), { method: "POST", body }), "Action ajoutée.", reload),
    });
  }

  return {
    board,
    statusPage: statuses.el,
    card,
    render: () => (renderBoard(), statuses.render()),
    isDragging: drops.isDragging,
    dropOnDay: (day) => drops.drop("date", day, day),
    addOnDay: (day) => newAction(FIRST_OPEN_STATUS, day),
  };
}

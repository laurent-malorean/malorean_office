// CRM : le Kanban des actions (une colonne par statut ; une action lâchée dans une autre colonne en prend le statut), la
// page d'un statut terminé (« Voir tout »), et ce qui se fait depuis une colonne ou un jour de « Ma semaine » : lâcher une
// carte, ajouter une action.

import { pageUrl } from "./api-client.js";
import { acceptDropsOnColumn, cardList } from "./board-view.js";
import { actionCard, lateInColumn, plural } from "./crm-cards.js";
import { allOfStatus, boardColumns, FIRST_OPEN_STATUS, initialStatus, projectForNewAction } from "./crm-model.js";
import { today } from "./dates.js";
import { actionBody, actionItems, openActionDialog, send } from "./crm-parts.js";
import { el } from "./dom.js";
import { quickAdd } from "./crm-quick-add.js";

// La page d'un statut terminé : toutes ses actions (celles des filtres), la plus récente d'abord, et « ← Kanban » pour revenir.
function statusPage({ filters, openAction, show }) {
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
      actionItems(actions, openAction, "Aucune action."),
    );
  }

  return { el: page, render, open: (status) => ((shown = status), render(), show("status")) };
}

// Crée l'action d'une ligne d'ajout rapide : sens OUT, date du jour, statut de la colonne, projet filtré s'il n'y en a qu'un.
const quickCreate = ({ api, workspace, filters, reload }) => (status, title, personId) =>
  send(() => api(pageUrl(workspace, "crm-actions", personId), { method: "POST", body: actionBody({
    direction: "OUT", status: initialStatus("OUT", status), date: today(), title, channel: "", description: "", project_id: projectForNewAction(filters.selected()),
  }) }), null, reload);

// crm() : le CRM lu ; filters : les filtres ; show(onglet) : change d'onglet ; reload() : relit l'écran.
export function boardPanel({ workspace, api, reload, openAction, dialog, filters, crm, show }) {
  const board = el("div", { class: "kanban crm-board", role: "region", "aria-label": "Kanban des actions" });
  const statuses = statusPage({ filters, openAction, show });
  let dragging = null; // l'action glissée

  const card = (a, day = today()) => actionCard(a, day, { projects: crm().projects, open: openAction, onDragStart: (dragged) => (dragging = dragged) });
  const put = (a, change, message) =>
    send(() => api(pageUrl(workspace, "crm-action", a.id), { method: "PUT", body: { ...actionBody(a), ...change, version: a.version } }), message, reload);

  // Lâcher la carte glissée : dans une colonne elle prend son statut, sur un jour de « Ma semaine » sa date.
  function dropWith(field, value, label) {
    const a = dragging;
    dragging = null;
    if (a[field] !== value) put(a, { [field]: value }, `« ${a.title} » : ${label}.`);
  }

  const quick = quickAdd({ people: () => crm().people, redraw: () => renderBoard(), create: quickCreate({ api, workspace, filters, reload }),
    details: (status, preset) => newAction(status, today(), preset) });

  function column({ status, cards, total }, day) {
    const accepts = () => dragging !== null;
    const onDrop = () => dropWith("status", status, status);
    return acceptDropsOnColumn(el("section", { class: "kanban-column" }, [
      el("div", { class: "kanban-column-header" }, [
        el("h2", { class: "kanban-column-title" }, [status]),
        el("span", { class: "kanban-count" }, [String(total)]),
        ...lateInColumn(cards, day),
      ]),
      cardList(cards.map((a) => card(a, day)), { accepts, onDrop }),
      ...(total > cards.length ? [el("button", { type: "button", class: "kanban-more", onclick: () => statuses.open(status) }, [`Voir tout (${total})`])] : []),
      quick.footer(status),
    ]), { accepts, onDrop });
  }

  function renderBoard() {
    const day = today();
    board.replaceChildren(...boardColumns(filters.shown()).map((c) => column(c, day)));
  }

  // Une nouvelle action, depuis une colonne (à son statut, sauf une action IN qui naît en TODO) ou un jour (date donnée,
  // TODO), pour une personne choisie dans la fenêtre.
  function newAction(status, date = today(), preset = {}) {
    const a = { id: null, person: null, personId: preset.personId, direction: "OUT", status: initialStatus("OUT", status), date, title: preset.title ?? "", channel: "", description: "", project_id: projectForNewAction(filters.selected()) };
    openActionDialog(dialog, a, {
      statuses: crm().statuses, channels: crm().channels, workspace, people: crm().people, projects: crm().projects, columnStatus: status,
      save: (body) => send(() => api(pageUrl(workspace, "crm-actions", a.personId), { method: "POST", body }), "Action ajoutée.", reload),
    });
  }

  return {
    board,
    statusPage: statuses.el,
    card,
    render: () => (renderBoard(), statuses.render()),
    isDragging: () => dragging !== null,
    dropOnDay: (day) => dropWith("date", day, day),
    addOnDay: (day) => newAction(FIRST_OPEN_STATUS, day),
  };
}

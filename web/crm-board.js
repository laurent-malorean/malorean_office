// CRM : le Kanban des actions (une colonne par statut ; une action lâchée dans une autre colonne en prend le statut ; une colonne
// terminée montre 10 actions, « Afficher 10 de plus » en montre davantage), et ce qui se fait depuis une colonne ou un jour de
// « Ma semaine » : lâcher une carte, ajouter une action.

import { pageUrl, workspaceUrl } from "./api-client.js";
import { boardColumn } from "./board-view.js";
import { actionCard, lateInColumn } from "./crm-cards.js";
import { actionTags, boardColumns, FIRST_OPEN_STATUS, initialStatus, moreShown, projectForNewAction } from "./crm-model.js";
import { today } from "./dates.js";
import { actionBody, openActionDialog, send } from "./crm-parts.js";
import { el } from "./dom.js";
import { cardDrops } from "./crm-drops.js";
import { quickAdd } from "./crm-quick-add.js";
import { stepControls } from "./crm-steps.js";

// Crée l'action d'une ligne d'ajout rapide : date du jour, statut de la colonne, projet filtré s'il n'y en a qu'un ;
// sans personne, l'action est celle du CRM lui-même.
const quickCreate = ({ api, workspace, filters, reload, crm }) => (status, title, personId) =>
  send(() => api(pageUrl(workspace, "crm-actions", crm().id), { method: "POST", body: actionBody({
    status: initialStatus(status), date: today(), title, channel: "", description: "", project_id: projectForNewAction(filters.selected()),
    persons: personId ? [{ id: personId }] : [],
  }) }), null, reload);

// crm() : le CRM lu ; filters : les filtres ; reload() : relit l'écran.
export function boardPanel({ workspace, api, reload, openAction, dialog, filters, crm }) {
  const board = el("div", { class: "kanban crm-board", role: "region", "aria-label": "Kanban des actions" });
  const extra = {}; // pour chaque statut terminé, combien d'actions de plus ont été demandées (« Afficher 10 de plus »)
  const steps = stepControls({ api, workspace, board, crm, reload, redraw: () => renderBoard() });
  const drops = cardDrops({ api, workspace, reload, filters, crm });
  const card = (a, day = today()) => actionCard(a, day, { projects: crm().projects, open: openAction, onDragStart: drops.start });
  const quick = quickAdd({ people: () => crm().people, redraw: () => renderBoard(), create: quickCreate({ api, workspace, filters, reload, crm }),
    details: (status, preset) => newAction(status, today(), preset) });

  function column({ status, cards, total, remaining }, day) {
    const header = steps.header(status, total, lateInColumn(cards, day));
    const showMore = () => ((extra[status] = moreShown(extra, status)), renderBoard());
    const more = remaining > 0 ? [el("button", { type: "button", class: "kanban-more", onclick: showMore }, [`Afficher 10 de plus (${remaining} restante${remaining > 1 ? "s" : ""})`])] : [];
    const section = boardColumn({ header, tiles: cards.map((a) => card(a, day)), footer: [...more, quick.footer(status)], accepts: drops.isDragging, onDrop: (place) => drops.drop("status", status, status, place) });
    return steps.receive(section, status);
  }

  function renderBoard() {
    const day = today();
    board.replaceChildren(...steps.withAdd(boardColumns(filters.shown(), crm().statuses, extra).map((c) => column(c, day))));
  }

  // Une nouvelle action depuis une colonne (à son statut) ou un jour (date donnée, TODO), avec les personnes qu'on choisit dans la fenêtre.
  function newAction(status, date = today(), preset = {}) {
    const first = crm().people.find((p) => p.id === preset.personId);
    const a = { id: null, persons: first ? [{ id: first.id, title: first.title, company: first.company || "NODATA" }] : [], status: initialStatus(status), date, title: preset.title ?? "", channel: "", description: "", project_id: projectForNewAction(filters.selected()) };
    openActionDialog(dialog, a, {
      statuses: crm().statuses, channels: crm().channels, workspace, searchNotes: (query) => api(workspaceUrl(workspace, `search?q=${encodeURIComponent(query)}`)), people: crm().people, projects: crm().projects, tags: actionTags(crm().actions),
      save: (body) => send(() => api(pageUrl(workspace, "crm-actions", crm().id), { method: "POST", body }), "Action ajoutée.", reload),
    });
  }

  return {
    board,
    card,
    render: renderBoard,
    isDragging: drops.isDragging,
    dropOnDay: (day) => drops.drop("date", day, day),
    addOnDay: (day) => newAction(FIRST_OPEN_STATUS, day),
  };
}

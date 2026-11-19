// CRM : lâcher une carte d'action sur une colonne du Kanban (elle en prend le statut, et la place où elle tombe si la colonne
// est en cours) ou sur un jour de « Ma semaine » (elle en prend la date).

import { pageUrl, workspaceUrl } from "./api-client.js";
import { boardColumns, isOpen, orderedWith } from "./crm-model.js";
import { actionBody, send } from "./crm-parts.js";

// Les actions de la colonne `status`, dans l'ordre voulu une fois `a` lâchée à `place` ; null s'il n'y a rien à classer : une
// colonne terminée n'a pas d'ordre à la main, un filtre cache des cartes (la place où la lâcher serait fausse), ou la carte
// est lâchée là où elle est déjà.
function columnOrder(a, status, place, filters, crm) {
  if (!isOpen(status) || filters.active()) return null;
  const ids = boardColumns(filters.shown(), crm().statuses).find((column) => column.status === status).cards.map((card) => card.id);
  const ordered = orderedWith(ids, a.id, place);
  return ordered.join() === ids.join() ? null : ordered;
}

// filters : les filtres de l'écran ; crm() : le CRM lu ; reload() : relit l'écran.
export function cardDrops({ api, workspace, reload, filters, crm }) {
  let dragging = null; // l'action glissée
  const change = (a, field, value) =>
    api(pageUrl(workspace, "crm-action", a.id), { method: "PUT", body: { ...actionBody(a), [field]: value, version: a.version } });
  const order = (ids) => api(workspaceUrl(workspace, `crm-order/${crm().id}`), { method: "PUT", body: { ids } });

  // Lâcher la carte glissée : field vaut value (le statut de la colonne, la date du jour) ; label : ce que dit la notification.
  function drop(field, value, label, place) {
    const a = dragging;
    dragging = null;
    const ids = field === "status" ? columnOrder(a, value, place, filters, crm) : null;
    const moved = a[field] !== value;
    if (!moved && !ids) return;
    send(async () => {
      if (moved) await change(a, field, value);
      if (ids) await order(ids);
    }, moved ? `« ${a.title} » : ${label}.` : null, reload);
  }

  return { start: (a) => (dragging = a), isDragging: () => dragging !== null, drop };
}

// CRM : les étapes du Kanban, les colonnes d'entre TODO et Done, à elles : on les ajoute (« + Ajouter une étape »), les renomme
// au clic sur leur titre, les retire (×) et les glisse par leur en-tête. TODO, Done et Cancel sont fixes.

import { workspaceUrl } from "./api-client.js";
import { insertionIndex } from "./board-view.js";
import { confirmDialog } from "./confirm.js";
import { addStep, moveStep, removeStep, renameStep, stepsOf } from "./crm-model.js";
import { send } from "./crm-parts.js";
import { el } from "./dom.js";
import { renameInPlace } from "./kanban-view.js";
import { lineInput } from "./line-input.js";

// Retirer une étape : on demande d'abord si elle a des actions (elles repartent en TODO).
async function confirmRemoval(status, count) {
  if (!count) return true;
  const message = `« ${status} » sera retirée ; ses ${count} action${count > 1 ? "s" : ""} repartent en TODO.`;
  return confirmDialog({ title: "Retirer cette étape ?", message, confirm: "Supprimer" });
}

// L'en-tête d'une étape : son titre se renomme au clic, « × » la retire, et on la glisse par là.
function stepHeader({ status, count, extras, rename, remove, startDrag, endDrag, redraw }) {
  const title = el("h2", { class: "kanban-column-title", tabindex: "0", title: "Cliquer pour renommer" }, [status]);
  title.addEventListener("click", () => renameInPlace(title, status, (name) => (name.trim() && name.trim() !== status ? rename(name.trim()) : redraw()), redraw));
  const header = el("div", { class: "kanban-column-header", draggable: "true" }, [
    title, el("span", { class: "kanban-count" }, [String(count)]), ...extras,
    el("button", { type: "button", class: "kanban-icon-button", "aria-label": `Supprimer l'étape ${status}`, title: "Retirer cette étape", onclick: remove }, ["×"]),
  ]);
  header.addEventListener("dragstart", (event) => {
    startDrag();
    event.dataTransfer.setData("text/plain", status);
    event.dataTransfer.effectAllowed = "move";
  });
  header.addEventListener("dragend", endDrag);
  return header;
}

// board : l'élément qui porte les colonnes ; crm() : le CRM lu ; reload() : relit l'écran ; redraw() : redessine le tableau.
export function stepControls({ api, workspace, board, crm, reload, redraw }) {
  let dragging = null; // l'étape glissée (son nom)
  let adding = false; // la saisie du nom d'une nouvelle étape est ouverte
  const steps = () => stepsOf(crm().statuses);
  const save = (plan) => plan && send(() => api(workspaceUrl(workspace, `crm-steps/${crm().id}`), { method: "PUT", body: { steps: plan } }), null, reload);
  const addInput = () => {
    const input = lineInput({
      className: "kanban-inline", label: "Nom de l'étape",
      onEnter: (name) => ((adding = false), save(addStep(crm().statuses, name)) || redraw()),
      onEscape: () => ((adding = false), redraw()),
    });
    queueMicrotask(() => input.isConnected && input.focus());
    return input;
  };

  return {
    // L'en-tête d'une colonne : titre et nombre d'actions (+ extras) ; une étape peut en plus être renommée, retirée et glissée.
    header(status, count, extras) {
      if (!steps().includes(status)) return el("div", { class: "kanban-column-header" }, [el("h2", { class: "kanban-column-title" }, [status]), el("span", { class: "kanban-count" }, [String(count)]), ...extras]);
      return stepHeader({
        status, count, extras, redraw, startDrag: () => (dragging = status), endDrag: () => (dragging = null),
        rename: (name) => save(renameStep(crm().statuses, status, name)),
        remove: async () => (await confirmRemoval(status, count)) && save(removeStep(crm().statuses, status)),
      });
    },

    // Une colonne d'étape reçoit une autre étape glissée, avant ou après elle.
    receive(section, status) {
      if (!steps().includes(status)) return section;
      section.classList.add("crm-step");
      section.addEventListener("dragover", (event) => dragging && event.preventDefault());
      section.addEventListener("drop", (event) => {
        if (!dragging) return;
        event.preventDefault();
        const from = steps().indexOf(dragging);
        dragging = null;
        save(moveStep(crm().statuses, from, insertionIndex(board, ".crm-step", event.clientX, "x")));
      });
      return section;
    },

    // Les colonnes, avec avant la première colonne terminée « + Ajouter une étape » (ou sa saisie).
    withAdd(columns) {
      const control = adding
        ? el("div", { class: "crm-step-add" }, [addInput()])
        : el("button", { type: "button", class: "kanban-add-column", "aria-label": "Ajouter une étape", onclick: () => ((adding = true), redraw()) }, ["+ Ajouter une étape"]);
      columns.splice(1 + steps().length, 0, control);
      return columns;
    },
  };
}

// CRM : l'ajout rapide d'une action, en bas d'une colonne du Kanban, comme sur un Kanban : un titre, Entrée, et on enchaîne.
// La date est celle du jour, le sens OUT, le statut celui de la colonne ; la personne se choisit dans la liste (la dernière
// choisie reste proposée). « Plus de détails » ouvre la fenêtre complète. Sans personne dans le CRM, le bouton ouvre la fenêtre.

import { personLabel } from "./crm-model.js";
import { el } from "./dom.js";
import { lineInput } from "./line-input.js";

// people() : les personnes du CRM ; create(statut, titre, personne) : crée l'action (rend vrai si c'est fait) ;
// details(statut, { title, personId }) : ouvre la fenêtre complète ; redraw() : redessine le tableau.
export function quickAdd({ people, create, details, redraw }) {
  let open = null; // le statut de la colonne dont la ligne est ouverte
  let person = null; // la dernière personne choisie (« » : sans personne) ; null : pas encore choisie, la première
  let draft = ""; // le titre en cours de saisie : gardé quand le tableau est redessiné

  function row(status) {
    const who = el("select", { class: "crm-input", "aria-label": "Personne" }, [
      el("option", { value: "", selected: person === "" }, ["— Sans personne —"]),
      ...people().map((p) => el("option", { value: p.id, selected: p.id === person }, [personLabel(p)])),
    ]);
    const close = () => ((open = null), (draft = ""), redraw());
    const title = lineInput({
      className: "kanban-inline", label: "Titre de l'action", value: draft, onEscape: close,
      onEnter: async (text) => {
        person = who.value;
        draft = "";
        if (!(await create(status, text, person))) draft = text; // refusée : le titre reste à corriger
        redraw(); // la ligne reste ouverte, prête pour la suivante
      },
    });
    who.addEventListener("change", () => (person = who.value));
    title.addEventListener("input", () => (draft = title.value));
    queueMicrotask(() => title.isConnected && title.focus());
    const more = el("button", { type: "button", class: "kanban-link-button", onclick: () => (details(status, { title: draft, personId: who.value }), close()) }, ["Plus de détails"]);
    return el("div", { class: "crm-quick-add" }, [title, el("div", { class: "crm-quick-add-line" }, [who, more])]);
  }

  // Le bas d'une colonne : le bouton « Ajouter une action », ou la ligne d'ajout si elle est ouverte ici.
  function footer(status) {
    if (open === status) return row(status);
    const onclick = () => (people().length ? ((open = status), (person ??= people()[0].id), redraw()) : details(status, {}));
    return el("button", { type: "button", class: "kanban-add-card", "aria-label": "Ajouter une action", onclick }, ["+ Ajouter une action"]);
  }

  return { footer };
}

// CRM : l'ajout rapide d'une action, en bas d'une colonne du Kanban, comme sur un Kanban : un titre, Entrée, et on enchaîne.
// La date est celle du jour, le sens OUT, le statut celui de la colonne ; la personne se choisit dans la liste (la dernière
// choisie reste proposée). « Plus de détails » ouvre la fenêtre complète. Sans personne dans le CRM, le bouton ouvre la fenêtre.

import { el } from "./dom.js";

// people() : les personnes du CRM ; create(statut, titre, personne) : crée l'action (rend vrai si c'est fait) ;
// details(statut, { title, personId }) : ouvre la fenêtre complète ; redraw() : redessine le tableau.
export function quickAdd({ people, create, details, redraw }) {
  let open = null; // le statut de la colonne dont la ligne est ouverte
  let person = ""; // la dernière personne choisie
  let draft = ""; // le titre en cours de saisie : gardé quand le tableau est redessiné

  function row(status) {
    const title = el("input", { class: "kanban-inline", "aria-label": "Titre de l'action", placeholder: "Titre de l'action", autocomplete: "off", value: draft });
    const who = el("select", { class: "crm-input", "aria-label": "Personne" }, people().map((p) => el("option", { value: p.id, selected: p.id === person }, [p.title])));
    const close = () => ((open = null), (draft = ""), redraw());
    who.addEventListener("change", () => (person = who.value));
    title.addEventListener("input", () => (draft = title.value));
    title.addEventListener("keydown", async (event) => {
      if (event.key === "Escape") return close();
      if (event.key !== "Enter") return;
      event.preventDefault();
      if (!draft.trim()) return;
      person = who.value;
      const text = draft.trim();
      draft = "";
      if (!(await create(status, text, person))) draft = text; // refusée : le titre reste à corriger
      redraw(); // la ligne reste ouverte, prête pour la suivante
    });
    queueMicrotask(() => title.isConnected && title.focus());
    const more = el("button", { type: "button", class: "kanban-link-button", onclick: () => (details(status, { title: draft, personId: who.value }), close()) }, ["Plus de détails"]);
    return el("div", { class: "crm-quick-add" }, [title, el("div", { class: "crm-quick-add-line" }, [who, more])]);
  }

  // Le bas d'une colonne : le bouton « Ajouter une action », ou la ligne d'ajout si elle est ouverte ici.
  function footer(status) {
    if (open === status) return row(status);
    const onclick = () => (people().length ? ((open = status), (person ||= people()[0].id), redraw()) : details(status, {}));
    return el("button", { type: "button", class: "kanban-add-card", "aria-label": "Ajouter une action", onclick }, ["+ Ajouter une action"]);
  }

  return { footer };
}

// CRM : les filtres des actions, au-dessus du Kanban et de « Ma semaine » : « Tous les projets » et un bouton arrondi par
// projet (cumulables), puis la recherche d'une action (mot, personne, entreprise). Ils s'additionnent.

import { PROJECT_COLORS, projectInk } from "./crm-colors.js";
import { keptProjects, searchActions, toggleProject, visibleActions } from "./crm-model.js";
import { el } from "./dom.js";
import { searchBox } from "./search-box.js";

const ALL_PROJECTS_STYLE = "--project: var(--fg); --ink: var(--bg)";

// onChange() : les filtres ont changé, les écrans qui les suivent se redessinent.
export function filterBar({ onChange }) {
  let crm = null;
  let selected = new Set(); // les projets cochés (aucun : tous), gardés quand la page est relue
  const host = el("div", { class: "crm-filter-host" });
  const query = searchBox("une action");
  const person = el("select", { class: "crm-input", "aria-label": "Filtrer par personne" });
  const company = el("select", { class: "crm-input", "aria-label": "Filtrer par entreprise" });
  const find = el("div", { class: "crm-find" }, [query, person, company]);
  const read = () => ({ query: query.value, person: person.value, company: company.value });
  for (const input of [query, person, company]) input.addEventListener(input === query ? "input" : "change", onChange);

  // Les listes de la recherche : toutes les personnes, toutes les entreprises (NODATA comprise) ; le choix est gardé.
  function fillOptions() {
    const fill = (select, all, options) => {
      const chosen = select.value;
      select.replaceChildren(el("option", { value: "" }, [all]), ...options.map(([value, label]) => el("option", { value }, [label])));
      select.value = options.some(([value]) => value === chosen) ? chosen : "";
    };
    fill(person, "Toutes les personnes", crm.people.map((p) => [p.id, p.title]));
    fill(company, "Toutes les entreprises", [...crm.companies.map((c) => c.title), "NODATA"].map((title) => [title, title]));
  }

  const pill = (label, pressed, style, onclick) =>
    el("button", { type: "button", class: "crm-filter-pill", "aria-pressed": String(pressed), style, onclick }, [label]);

  function projectRow() {
    if (!crm.projects.length) return [];
    const choose = (next) => ((selected = next), draw(), onChange());
    return [el("div", { class: "crm-project-filter", role: "group", "aria-label": "Filtrer les actions par projet" }, [
      pill("Tous les projets", selected.size === 0, ALL_PROJECTS_STYLE, () => choose(new Set())),
      ...crm.projects.map((p) => {
        const color = PROJECT_COLORS[p.color] ?? "#9ca3af";
        return pill(p.title, selected.has(p.id), `--project: ${color}; --ink: ${projectInk(color)}`, () => choose(toggleProject(selected, p.id)));
      }),
    ])];
  }

  function draw() {
    selected = keptProjects(selected, crm.projects);
    host.replaceChildren(...projectRow(), find);
  }

  return {
    el: host,
    selected: () => selected,
    // Un filtre cache des cartes : on ne les range pas à la main (la place où lâcher serait fausse).
    active: () => selected.size > 0 || read().query.trim() !== "" || read().person !== "" || read().company !== "",
    // Depuis l'onglet « Projets » : ce projet seul.
    only: (projectId) => ((selected = new Set([projectId])), draw()),
    // Les actions montrées : celles des projets cochés, puis celles qui répondent à la recherche.
    shown: () => searchActions(visibleActions(crm.actions, selected), read()),
    render: (next) => ((crm = next), fillOptions(), draw()),
  };
}

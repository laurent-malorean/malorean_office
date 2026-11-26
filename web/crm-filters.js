// CRM : les filtres des actions, au-dessus du Kanban et de « Ma semaine » : « Tous les projets » et un bouton arrondi par
// projet (cumulables), la recherche d'une action (mot, personne, entreprise), puis un bouton par tag du CRM (cumulables : une
// action reste si elle porte au moins un des tags cochés). Ils s'additionnent.

import { projectColor, projectInk } from "./crm-colors.js";
import { actionTags, keptProjects, searchActions, toggleProject, visibleActions } from "./crm-model.js";
import { tagChip } from "./kanban-view.js";
import { plain } from "./text-search.js";
import { toggled } from "./selection.js";
import { el } from "./dom.js";
import { searchBox } from "./search-box.js";

const ALL_PROJECTS_STYLE = "--project: var(--fg); --ink: var(--bg)";

// Les tags cochés, et un bouton par tag des actions ; un tag qui n'est plus sur aucune action n'est plus coché. toggle() :
// un tag a été coché ou décoché.
export function tagFilter(toggle, what = "actions") {
  let ticked = new Set(); // aucun : toutes les actions ; gardés quand la page est relue
  return {
    ticked: () => ticked,
    row(items) {
      const names = actionTags(items);
      ticked = new Set([...ticked].filter((tag) => names.some((name) => plain(name) === plain(tag))));
      if (!names.length) return [];
      return [el("div", { class: "kanban-tag-filter crm-tag-filter", role: "group", "aria-label": `Filtrer les ${what} par tag` },
        names.map((name) => tagChip(name, { pressed: ticked.has(name), onclick: () => ((ticked = toggled(ticked, name)), toggle()) })))];
    },
  };
}

// onChange() : les filtres ont changé, les écrans qui les suivent se redessinent.
export function filterBar({ onChange }) {
  let crm = null;
  let selected = new Set(); // les projets cochés (aucun : tous), gardés quand la page est relue
  const tags = tagFilter(() => (draw(), onChange()));
  const host = el("div", { class: "crm-filter-host" });
  const query = searchBox("une action");
  const person = el("select", { class: "crm-input", "aria-label": "Filtrer par personne" });
  const company = el("select", { class: "crm-input", "aria-label": "Filtrer par entreprise" });
  const find = el("div", { class: "crm-find" }, [query, person, company]);
  const read = () => ({ query: query.value, person: person.value, company: company.value, tags: tags.ticked() });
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
        const color = projectColor(p.color);
        return pill(p.title, selected.has(p.id), `--project: ${color}; --ink: ${projectInk(color)}`, () => choose(toggleProject(selected, p.id)));
      }),
    ])];
  }

  function draw() {
    selected = keptProjects(selected, crm.projects);
    host.replaceChildren(...projectRow(), find, ...tags.row(crm.actions));
  }

  return {
    el: host,
    selected: () => selected,
    // Un filtre cache des cartes : on ne les range pas à la main (la place où lâcher serait fausse).
    active: () => selected.size > 0 || tags.ticked().size > 0 || read().query.trim() !== "" || read().person !== "" || read().company !== "",
    // Depuis l'onglet « Projets » : ce projet seul.
    only: (projectId) => ((selected = new Set([projectId])), draw()),
    // Les actions montrées : celles des projets cochés, puis celles qui répondent à la recherche.
    shown: () => searchActions(visibleActions(crm.actions, selected), read()),
    render: (next) => ((crm = next), fillOptions(), draw()),
  };
}

// CRM : la page d'un CRM, en onglets : le Kanban de ses actions ; ses personnes (dépliables sur leurs actions, une
// recherche, « Nouvelle personne ») ; ses entreprises (NODATA d'abord : les personnes sans entreprise ; « Nouvelle
// entreprise »). Une action est une page à elle : elle
// s'ajoute, se modifie et part à la corbeille depuis une fenêtre (crm-parts.js), commune avec les fiches
// (crm-sheets.js) ; dans le Kanban, la glisser dans une autre colonne change son statut. Chaque geste est envoyé au
// serveur avec la version de la page touchée, puis l'écran est relu. Les règles sans écran sont dans crm-model.js ; les
// colonnes de cartes et le glisser-déposer, communs avec le Kanban, dans board-view.js.

import { pageUrl } from "./api-client.js";
import { boardPanel } from "./crm-board.js";
import { filterBar } from "./crm-filters.js";
import { companiesPanel, peoplePanel } from "./crm-lists.js";
import { actionTags } from "./crm-model.js";
import { today } from "./dates.js";
import { actionDialog, actionOpener, send, tagsEditor } from "./crm-parts.js";
import { projectsPanel } from "./crm-projects.js";
import { weekPanel } from "./crm-week.js";
import { el } from "./dom.js";

export { attachCrmCompany, attachCrmPerson } from "./crm-sheets.js";

const TABS = [["kanban", "Kanban"], ["week", "Ma semaine"], ["people", "Personnes"], ["companies", "Entreprises"], ["projects", "Projets"]];
const FILTERED = ["kanban", "week"]; // les onglets que les filtres des actions suivent

const tabPanel = (name, children) => el("div", { role: "tabpanel", "aria-label": name }, children);

// La ligne des onglets, les filtres et les panneaux ; show(nom) en affiche un.
function crmTabs({ board, week, people, companies, projects, filters }) {
  const tabs = Object.fromEntries(TABS.map(([key, label]) => [key, el("button", { type: "button", role: "tab", class: "crm-tab", onclick: () => show(key) }, [label])]));
  const panels = {
    kanban: tabPanel("Kanban", [board.board]),
    week: tabPanel("Ma semaine", [week.el]),
    people: people.el,
    companies: companies.el,
    projects: tabPanel("Projets", [el("div", { class: "crm-toolbar" }, [projects.toolbar]), projects.row, projects.tagRow, projects.rows]),
  };

  function show(name) {
    for (const [key, button] of Object.entries(tabs)) {
      const chosen = key === name;
      button.setAttribute("aria-selected", String(chosen));
      button.classList.toggle("chosen", chosen);
    }
    for (const [key, panel] of Object.entries(panels)) panel.hidden = key !== name;
    filters.el.hidden = !FILTERED.includes(name);
  }

  return { show, nodes: [el("div", { class: "crm-tabs", role: "tablist" }, Object.values(tabs)), filters.el, ...Object.values(panels)] };
}

export async function attachCrm({ container, workspace, pageId, api }) {
  const url = pageUrl(workspace, "crm", pageId);
  let crm = await api(url);
  const reload = async () => ((crm = await api(url)), render());
  const dialog = actionDialog();
  const openAction = actionOpener({ dialog, api, workspace, reload, lists: () => ({ statuses: crm.statuses, channels: crm.channels, projects: crm.projects, people: crm.people, tags: actionTags(crm.actions) }) });
  const shared = { workspace, api, pageId, openAction, crm: () => crm, unfolded: new Set() }; // unfolded : les personnes dépliées

  const filters = filterBar({ onChange: () => (board.render(), week.render(filters.shown(), today())) });
  const board = boardPanel({ workspace, api, reload, openAction, dialog, filters, crm: () => crm });
  const week = weekPanel({ card: (a) => board.card(a), accepts: board.isDragging, onDrop: board.dropOnDay, onAdd: board.addOnDay });
  const people = peoplePanel(shared);
  const companies = companiesPanel(shared);
  const projects = projectsPanel({ api, workspace, pageId, reload, openAction, onShow: (project) => showProject(project.id) });

  const ui = crmTabs({ board, week, people, companies, projects, filters });
  const show = ui.show;
  const crmTags = el("div", { class: "crm-own-tags" }); // les tags du CRM lui-même, au-dessus des onglets
  container.replaceChildren(crmTags, ...ui.nodes, dialog);
  let shownTags = null;
  const drawTags = () => {
    if (JSON.stringify(shownTags) === JSON.stringify(crm.tags)) return; // pas de nouvelle saisie tant que rien n'a changé
    shownTags = crm.tags;
    crmTags.replaceChildren(tagsEditor({
      tags: crm.tags ?? [], known: actionTags([...crm.actions, ...crm.people, ...crm.projects]),
      save: (tags) => send(async () => {
        const { version } = await api(pageUrl(workspace, "pages", pageId)); // la version de la page du CRM
        await api(pageUrl(workspace, "crm-tags", pageId), { method: "PUT", body: { tags, version } });
      }, null, reload),
    }));
  };

  // Depuis l'onglet « Projets » : le Kanban, filtré sur ce projet seul.
  function showProject(projectId) {
    filters.only(projectId);
    show("kanban");
    board.render();
    week.render(filters.shown(), today());
  }

  function render() {
    filters.render(crm);
    drawTags();
    board.render();
    week.render(filters.shown(), today());
    people.render();
    companies.render();
    projects.render(crm);
  }

  show("kanban");
  render();
  return {
    // Changé ailleurs (une IA, un autre onglet, Obsidian) : relu, sauf pendant une saisie ou un glisser.
    refresh: async () => {
      if (dialog.open || board.isDragging() || people.busy() || companies.busy() || projects.busy()) return;
      await reload();
    },
  };
}

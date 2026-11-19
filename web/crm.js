// CRM : la page d'un CRM, en onglets : le Kanban de ses actions ; ses personnes (dépliables sur leurs actions, une
// recherche, « Nouvelle personne ») ; ses entreprises (NODATA d'abord : les personnes sans entreprise ; « Nouvelle
// entreprise »). Au bout de la ligne des onglets, le nombre d'actions en cours. Une action est une page à elle : elle
// s'ajoute, se modifie et part à la corbeille depuis une fenêtre (crm-parts.js), commune avec les fiches
// (crm-sheets.js) ; dans le Kanban, la glisser dans une autre colonne change son statut. Chaque geste est envoyé au
// serveur avec la version de la page touchée, puis l'écran est relu. Les règles sans écran sont dans crm-model.js ; les
// colonnes de cartes et le glisser-déposer, communs avec le Kanban, dans board-view.js.

import { pageUrl } from "./api-client.js";
import { el, pageHref } from "./dom.js";
import { cardList, cardTile } from "./board-view.js";
import {
  actionsOf, allOfStatus, boardColumns, filterCompanies, filterPeople, initialStatus, isDueToday, keptProjects, lateCount, lateDays, lateLabel, openByUrgency, openCount, openLabel,
  projectForNewAction, searchActions, toggleProject, today, urgencyOf, visibleActions,
} from "./crm-model.js";
import { actionBody, actionDialog, actionItems, actionOpener, nameInput, openActionDialog, projectTag, send } from "./crm-parts.js";

import { PROJECT_COLORS, projectInk } from "./crm-colors.js";
import { projectsPanel } from "./crm-projects.js";
import { weekPanel } from "./crm-week.js";

export { attachCrmCompany, attachCrmPerson } from "./crm-sheets.js";

const TABS = [["kanban", "Kanban"], ["week", "Ma semaine"], ["people", "Personnes"], ["companies", "Entreprises"], ["projects", "Projets"]];
const plural = (n, word) => `${n} ${word}${n > 1 ? "s" : ""}`;

export async function attachCrm({ container, workspace, pageId, api }) {
  const url = pageUrl(workspace, "crm", pageId);
  let crm = await api(url);
  let query = "";
  let companyQuery = "";
  let dragging = null; // l'action glissée dans le Kanban
  let tab = "kanban"; // l'onglet affiché
  let actionSearch = { query: "", person: "", company: "" }; // la recherche d'actions du Kanban
  let selected = new Set(); // les projets cochés dans le filtre du Kanban (aucun : tous) ; gardés quand la page est relue
  const unfoldedCompanies = new Set(); // les entreprises dépliées sur leurs personnes (NODATA : « nodata »)
  const unfolded = new Set(); // les personnes dépliées sur leurs actions (gardées quand la page est relue)

  const reload = async () => {
    crm = await api(url);
    render();
  };
  const dialog = actionDialog();
  const openAction = actionOpener({ dialog, api, workspace, reload, lists: () => ({ statuses: crm.statuses, channels: crm.channels, projects: crm.projects }) });

  const board = el("div", { class: "kanban crm-board", role: "region", "aria-label": "Kanban des actions" });
  const filter = el("div", { class: "crm-filter-host" }); // la rangée de projets ; absente si le CRM n'a pas de projet
  const search = el("input", { class: "crm-search", type: "search", placeholder: "Rechercher une personne", "aria-label": "Rechercher une personne" });
  search.addEventListener("input", () => ((query = search.value), renderPeople()));
  const searchCompany = el("input", { class: "crm-search", type: "search", placeholder: "Rechercher une entreprise", "aria-label": "Rechercher une entreprise" });
  searchCompany.addEventListener("input", () => ((companyQuery = searchCompany.value), renderCompanies()));
  const findQuery = el("input", { class: "crm-search", type: "search", placeholder: "Rechercher une action", "aria-label": "Rechercher une action" });
  const findPerson = el("select", { class: "crm-input", "aria-label": "Filtrer par personne" });
  const findCompany = el("select", { class: "crm-input", "aria-label": "Filtrer par entreprise" });
  const findBar = el("div", { class: "crm-find" }, [findQuery, findPerson, findCompany]);
  const findChanged = () => {
    actionSearch = { query: findQuery.value, person: findPerson.value, company: findCompany.value };
    renderBoard();
    renderWeek();
    renderStatusPage();
  };
  for (const input of [findQuery, findPerson, findCompany]) input.addEventListener(input === findQuery ? "input" : "change", findChanged);
  const newPerson = nameInput({
    workspace, button: "Nouvelle personne", label: "Prénom et nom",
    create: (title) => api(pageUrl(workspace, "crm-people", pageId), { method: "POST", body: { title, fields: {} } }),
    created: (title) => `« ${title} » ajoutée au CRM.`,
  });
  const newCompany = nameInput({
    workspace, button: "Nouvelle entreprise", label: "Nom de l'entreprise",
    create: (title) => api(pageUrl(workspace, "crm-companies", pageId), { method: "POST", body: { title, fields: {} } }),
    created: (title) => `« ${title} » ajoutée au CRM.`,
  });
  const week = weekPanel({ card: (a) => actionCard(a, today()), accepts: () => dragging !== null, onDrop: (day) => moveToDay(day), onAdd: (day) => newAction("TODO", day) });
  const projects = projectsPanel({ api, workspace, pageId, reload, onShow: (project) => showProject(project.id), openAction });
  const people = el("div", { class: "crm-people" });
  const companies = el("div", { class: "crm-companies" });
  const tabs = Object.fromEntries(TABS.map(([key, label]) => [key, el("button", { type: "button", role: "tab", class: "crm-tab", onclick: () => show(key) }, [label])]));
  const count = el("span", { class: "crm-open-count" });
  const statusPage = el("div", { class: "crm-status-page" }); // toutes les actions d'un statut terminé (« Voir tout »)
  let statusShown = null;
  const panels = {
    kanban: el("div", { role: "tabpanel", "aria-label": "Kanban" }, [board]),
    week: el("div", { role: "tabpanel", "aria-label": "Ma semaine" }, [week.el]),
    people: el("div", { role: "tabpanel", "aria-label": "Personnes" }, [el("div", { class: "crm-toolbar" }, [search, newPerson.button]), newPerson.row, people]),
    companies: el("div", { role: "tabpanel", "aria-label": "Entreprises" }, [el("div", { class: "crm-toolbar" }, [searchCompany, newCompany.button]), newCompany.row, companies]),
    status: el("div", { role: "tabpanel", "aria-label": "Actions terminées" }, [statusPage]),
    projects: el("div", { role: "tabpanel", "aria-label": "Projets" }, [el("div", { class: "crm-toolbar" }, [projects.toolbar]), projects.row, projects.rows]),
  };
  container.replaceChildren(el("div", { class: "crm-tabs", role: "tablist" }, [...Object.values(tabs), count]), filter, ...Object.values(panels), dialog);

  function show(name) {
    tab = name;
    for (const [key, button] of Object.entries(tabs)) {
      button.setAttribute("aria-selected", String(key === tab || (tab === "status" && key === "kanban")));
      button.classList.toggle("chosen", key === tab || (tab === "status" && key === "kanban"));
    }
    for (const [key, panel] of Object.entries(panels)) panel.hidden = key !== tab;
    filter.hidden = !["kanban", "week", "status"].includes(tab); // les filtres valent pour le Kanban et pour la semaine
  }

  function render() {
    const open = openCount(crm.actions);
    count.textContent = openLabel(open, lateCount(crm.actions, today()));
    count.classList.toggle("none", open === 0);
    renderFindOptions();
    renderFilter();
    renderBoard();
    renderWeek();
    renderStatusPage();
    renderPeople();
    renderCompanies();
    projects.render(crm);
  }

  // --- Filtre par projets : « Tous les projets », puis un bouton arrondi par projet ; les projets cochés s'additionnent ---

  // Les listes de la recherche : toutes les personnes, toutes les entreprises (NODATA comprise) ; le choix est gardé.
  function renderFindOptions() {
    const fill = (select, all, options) => {
      const chosen = select.value;
      select.replaceChildren(el("option", { value: "" }, [all]), ...options.map(([value, label]) => el("option", { value }, [label])));
      select.value = options.some(([value]) => value === chosen) ? chosen : "";
    };
    fill(findPerson, "Toutes les personnes", crm.people.map((p) => [p.id, p.title]));
    fill(findCompany, "Toutes les entreprises", [...crm.companies.map((c) => c.title), "NODATA"].map((title) => [title, title]));
    actionSearch = { query: findQuery.value, person: findPerson.value, company: findCompany.value };
  }

  const shownActions = () => searchActions(visibleActions(crm.actions, selected), actionSearch);

  function renderFilter() {
    selected = keptProjects(selected, crm.projects);
    const pill = (label, pressed, onclick, style = "") =>
      el("button", { type: "button", class: "crm-filter-pill", "aria-pressed": String(pressed), style, onclick }, [label]);
    const choose = (next) => ((selected = next), renderFilter(), renderBoard(), renderWeek());
    filter.replaceChildren(...(crm.projects.length
      ? [el("div", { class: "crm-project-filter", role: "group", "aria-label": "Filtrer les actions par projet" }, [
          pill("Tous les projets", selected.size === 0, () => choose(new Set()), "--project: var(--fg); --ink: var(--bg)"),
          ...crm.projects.map((p) => {
            const color = PROJECT_COLORS[p.color] ?? "#9ca3af";
            return pill(p.title, selected.has(p.id), () => choose(toggleProject(selected, p.id)), `--project: ${color}; --ink: ${projectInk(color)}`);
          }),
        ])]
      : []), findBar);
  }

  // Depuis l'onglet « Projets » : le Kanban, filtré sur ce projet seul.
  function showProject(projectId) {
    selected = new Set([projectId]);
    show("kanban");
    renderFilter();
    renderBoard();
  }

  // --- Kanban : une colonne par statut ; une action lâchée dans une autre colonne en prend le statut ---

  function renderBoard() {
    const day = today();
    board.replaceChildren(
      ...boardColumns(shownActions()).map(({ status, cards, total }) =>
        el("section", { class: "kanban-column" }, [
          el("div", { class: "kanban-column-header" }, [
            el("h2", { class: "kanban-column-title" }, [status]),
            el("span", { class: "kanban-count" }, [String(total)]),
            ...lateInColumn(cards, day),
          ]),
          cardList(cards.map((a) => actionCard(a, day)), { accepts: () => dragging !== null, onDrop: () => drop(status) }),
          ...(total > cards.length ? [el("button", { type: "button", class: "kanban-more", onclick: () => openStatusPage(status) }, [`Voir tout (${total})`])] : []),
          el("button", { type: "button", class: "kanban-add-card", "aria-label": "Ajouter une action", onclick: () => newAction(status) }, ["+ Ajouter une action"]),
        ]),
      ),
    );
  }

  // La page d'un statut terminé : toutes ses actions (celles du filtre par projets), la plus récente d'abord.
  function openStatusPage(status) {
    statusShown = status;
    renderStatusPage();
    show("status");
  }

  function renderStatusPage() {
    if (!statusShown) return;
    const actions = allOfStatus(shownActions(), statusShown);
    statusPage.replaceChildren(
      el("div", { class: "crm-status-head" }, [
        el("button", { type: "button", class: "crm-status-back", onclick: () => show("kanban") }, ["← Kanban"]),
        el("h2", {}, [`${statusShown} · ${plural(actions.length, "action")}`]),
      ]),
      actionItems(actions, openAction, "Aucune action."),
    );
  }

  // Le nombre d'actions en retard d'une colonne, en rouge à côté de son nombre de cartes ; rien s'il n'y en a pas.
  function lateInColumn(cards, day) {
    const late = lateCount(cards, day);
    return late ? [el("span", { class: "crm-late-count", title: `${late} en retard`, "aria-label": `${late} en retard` }, [String(late)])] : [];
  }

  // Une action en retard porte une pastille rouge à la place de sa date ; celle du jour, une pastille orange.
  function actionCard(a, day) {
    const project = crm.projects.find((p) => p.id === a.project_id);
    const late = lateDays(a, day);
    const due = isDueToday(a, day);
    const when = late
      ? el("span", { class: "crm-card-badge late" }, [lateLabel(late)])
      : due
        ? el("span", { class: "crm-card-badge today" }, ["À faire aujourd'hui"])
        : a.date;
    return cardTile({
      className: `kanban-card crm-card ${a.direction.toLowerCase()}${late ? " late" : ""}${due ? " today" : ""}`,
      children: [
        el("div", { class: "crm-card-date" }, [when, ` · ${a.direction === "IN" ? "← IN" : "OUT →"}`]),
        el("div", { class: "kanban-card-title crm-card-title" }, [a.title]),
        el("div", { class: "crm-card-person" }, [`${a.person?.title ?? "?"} · ${a.company || "NODATA"}`]),
        ...(project ? [projectTag(project)] : []),
      ],
      label: a.title,
      onOpen: () => openAction(a),
      onDragStart: () => (dragging = a),
    });
  }

  function drop(status) {
    const a = dragging;
    dragging = null;
    if (a.status === status) return;
    send(() => api(pageUrl(workspace, "crm-action", a.id), { method: "PUT", body: { ...actionBody(a), status, version: a.version } }),
      `« ${a.title} » : ${status}.`, reload);
  }

  // Une nouvelle action, depuis une colonne : à son statut (sauf une action IN, qui naît en TODO), pour une personne
  // choisie dans la fenêtre.
  // Ma semaine : la carte glissée sur un jour prend sa date.
  function moveToDay(date) {
    const a = dragging;
    dragging = null;
    if (a.date === date) return;
    send(() => api(pageUrl(workspace, "crm-action", a.id), { method: "PUT", body: { ...actionBody(a), date, version: a.version } }),
      `« ${a.title} » : ${date}.`, reload);
  }

  function renderWeek() {
    week.render(shownActions(), today());
  }

  function newAction(status, date = today()) {
    const a = { id: null, person: null, direction: "OUT", status: initialStatus("OUT", status), date, title: "", channel: "", description: "", project_id: projectForNewAction(selected) };
    openActionDialog(dialog, a, {
      statuses: crm.statuses,
      channels: crm.channels,
      workspace,
      people: crm.people,
      projects: crm.projects,
      columnStatus: status,
      save: (body) => send(() => api(pageUrl(workspace, "crm-actions", a.personId), { method: "POST", body }), "Action ajoutée.", reload),
    });
  }

  // --- Personnes : nombre d'actions en cours ; dépliées, leurs actions ---

  function renderPeople() {
    const shown = filterPeople(crm.people, query);
    if (!crm.people.length) return people.replaceChildren(el("p", { class: "crm-empty" }, ["Aucune personne pour l'instant."]));
    if (!shown.length) return people.replaceChildren(el("p", { class: "crm-empty" }, ["Aucune personne ne correspond."]));
    people.replaceChildren(
      ...shown.map((p) => {
        const actions = actionsOf(crm.actions, p.id);
        const isUnfolded = unfolded.has(p.id);
        const fold = () => (isUnfolded ? unfolded.delete(p.id) : unfolded.add(p.id), renderPeople());
        return el("div", { class: "crm-person" }, [
          el("div", { class: "crm-person-row" }, [
            el("button", { type: "button", class: "crm-unfold", "aria-expanded": String(isUnfolded), "aria-label": `${isUnfolded ? "Replier" : "Déplier"} ${p.title}`, onclick: fold }, [isUnfolded ? "▾" : "▸"]),
            el("a", { class: "crm-person-name", href: pageHref(workspace, p.id) }, [p.title]),
            el("span", { class: "crm-person-meta" }, [[p.function, p.company].filter(Boolean).join(" · ")]),
            el("span", { class: "crm-person-open" }, [`${openCount(actions)} en cours`]),
          ]),
          ...(isUnfolded ? [el("div", { class: "crm-person-actions" }, [actionItems(actions, openAction, "Aucune action.")])] : []),
        ]);
      }),
    );
  }

  // --- Entreprises : NODATA d'abord (les personnes sans entreprise), puis les entreprises du CRM ---

  function renderCompanies() {
    const shown = filterCompanies(crm.companies, companyQuery);
    const day = today();
    const rows = [...(companyQuery.trim() ? [] : [{ id: null, title: "NODATA" }]), ...shown].map((c) => {
      const key = c.id ?? "nodata";
      const members = crm.people.filter((p) => (p.company_id ?? null) === c.id);
      const all = members.flatMap((p) => actionsOf(crm.actions, p.id));
      const isUnfolded = unfoldedCompanies.has(key);
      const fold = () => (isUnfolded ? unfoldedCompanies.delete(key) : unfoldedCompanies.add(key), renderCompanies());
      return el("div", { class: "crm-company-node" }, [
        el("div", { class: "crm-company-row" }, [
          unfoldButton(isUnfolded, c.title, fold),
          c.id ? el("a", { class: "crm-company-name", href: pageHref(workspace, c.id) }, [c.title]) : el("span", { class: "crm-company-name nodata" }, [c.title]),
          el("span", { class: "crm-company-people" }, [plural(members.length, "personne")]),
          urgencyPills(all, day),
          el("span", { class: "crm-company-open" }, [`${openCount(all)} en cours`]),
        ]),
        ...(isUnfolded ? [el("div", { class: "crm-company-members" }, members.map((p) => companyMember(p, day)))] : []),
      ]);
    });
    companies.replaceChildren(...rows);
  }

  // Une personne d'une entreprise : se déplie sur ses actions en cours, la plus en retard d'abord.
  function companyMember(p, day) {
    const actions = actionsOf(crm.actions, p.id);
    const isUnfolded = unfolded.has(p.id);
    const fold = () => (isUnfolded ? unfolded.delete(p.id) : unfolded.add(p.id), renderCompanies());
    return el("div", { class: "crm-person" }, [
      el("div", { class: "crm-person-row" }, [
        unfoldButton(isUnfolded, p.title, fold),
        el("a", { class: "crm-person-name", href: pageHref(workspace, p.id) }, [p.title]),
        urgencyPills(actions, day),
        el("span", { class: "crm-person-open" }, [`${openCount(actions)} en cours`]),
      ]),
      ...(isUnfolded ? [el("div", { class: "crm-person-actions" }, [actionItems(openByUrgency(actions), openAction, "Aucune action en cours.")])] : []),
    ]);
  }

  const unfoldButton = (isUnfolded, title, onclick) =>
    el("button", { type: "button", class: "crm-unfold", "aria-expanded": String(isUnfolded), "aria-label": `${isUnfolded ? "Replier" : "Déplier"} ${title}`, onclick }, [isUnfolded ? "▾" : "▸"]);

  // En rouge combien d'actions en retard, en ambre combien à faire aujourd'hui ; rien s'il n'y en a pas.
  function urgencyPills(actions, day) {
    const { late, today: due } = urgencyOf(actions, day);
    return el("span", { class: "crm-urgencies" }, [
      ...(late ? [el("span", { class: "crm-urgency late" }, [`${late} en retard`])] : []),
      ...(due ? [el("span", { class: "crm-urgency today" }, [`${due} aujourd'hui`])] : []),
    ]);
  }

  show(tab);
  render();
  return {
    // Changé ailleurs (une IA, un autre onglet, Obsidian) : relu, sauf pendant une saisie ou un glisser.
    refresh: async () => {
      if (dialog.open || dragging || newPerson.open() || newCompany.open() || projects.busy() || (search.matches(":focus") && query) || (searchCompany.matches(":focus") && companyQuery)) return;
      await reload();
    },
  };
}

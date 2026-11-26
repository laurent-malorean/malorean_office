// CRM : les onglets « Personnes » et « Entreprises ». Une personne se déplie sur ses actions ; une entreprise sur ses
// personnes, chacune sur ses actions en cours (la plus en retard d'abord). Entreprise et personne, même repliées, disent
// combien d'actions sont en retard et à faire aujourd'hui.

import { pageUrl } from "./api-client.js";
import { plural, unfoldButton, urgencyPills } from "./crm-cards.js";
import { actionsOf, filterByTags, filterCompanies, filterPeople, openByUrgency, openCount, uniqueActions } from "./crm-model.js";
import { tagFilter } from "./crm-filters.js";
import { today } from "./dates.js";
import { actionItems, nameInput } from "./crm-parts.js";
import { el, pageHref } from "./dom.js";
import { searchBox } from "./search-box.js";

// L'ajout d'une fiche (« Nouvelle personne », « Nouvelle entreprise ») : son bouton, sa ligne de saisie.
function newFiche({ workspace, api, pageId, route, button, label }) {
  return nameInput({
    workspace, button, label,
    create: (title) => api(pageUrl(workspace, route, pageId), { method: "POST", body: { title, fields: {} } }),
    created: (title) => `« ${title} » ajoutée au CRM.`,
  });
}

// Le panneau de l'onglet : sa barre (recherche, bouton), sa ligne de saisie, sa liste.
function panel(name, search, add, list, tagRow) {
  return el("div", { role: "tabpanel", "aria-label": name }, [el("div", { class: "crm-toolbar" }, [search, add.button]), add.row, tagRow, list]);
}

// Une personne qui se déplie sur ses actions : son nom (un lien vers sa fiche), `aside`, le nombre de ses actions en cours ;
// dépliée, `shown` (ou `empty` s'il n'y en a pas), chacune avec son projet (`projects` : ceux du CRM). unfolded : les
// personnes dépliées, gardées quand l'écran est redessiné.
function personItem({ workspace, person, actions, unfolded, render, openAction, aside, shown, empty, projects }) {
  const isUnfolded = unfolded.has(person.id);
  const fold = () => (isUnfolded ? unfolded.delete(person.id) : unfolded.add(person.id), render());
  return el("div", { class: "crm-person" }, [
    el("div", { class: "crm-person-row" }, [
      unfoldButton(isUnfolded, person.title, fold),
      el("a", { class: "crm-person-name", href: pageHref(workspace, person.id) }, [person.title]),
      aside,
      el("span", { class: "crm-person-open" }, [`${openCount(actions)} en cours`]),
    ]),
    ...(isUnfolded ? [el("div", { class: "crm-person-actions" }, [actionItems(shown, openAction, empty, { projects })])] : []),
  ]);
}

// unfolded : les personnes dépliées, gardées quand la page est relue et communes aux deux onglets.
export function peoplePanel({ workspace, api, pageId, openAction, crm, unfolded }) {
  let query = "";
  const search = searchBox("une personne");
  const add = newFiche({ workspace, api, pageId, route: "crm-people", button: "Nouvelle personne", label: "Prénom et nom" });
  const list = el("div", { class: "crm-people" });
  const tagFilters = tagFilter(() => render(), "personnes");
  const tagRow = el("div", { class: "crm-tab-tags" });
  search.addEventListener("input", () => ((query = search.value), render()));

  function row(p) {
    const actions = actionsOf(crm().actions, p.id);
    const meta = el("span", { class: "crm-person-meta" }, [[p.function, p.company].filter(Boolean).join(" · ")]);
    return personItem({ workspace, person: p, actions, unfolded, render, openAction, aside: meta, shown: actions, empty: "Aucune action.", projects: crm().projects });
  }

  function render() {
    tagRow.replaceChildren(...tagFilters.row(crm().people));
    const shown = filterByTags(filterPeople(crm().people, query), tagFilters.ticked());
    if (!crm().people.length) return list.replaceChildren(el("p", { class: "crm-empty" }, ["Aucune personne pour l'instant."]));
    if (!shown.length) return list.replaceChildren(el("p", { class: "crm-empty" }, ["Aucune personne ne correspond."]));
    list.replaceChildren(...shown.map(row));
  }

  return {
    el: panel("Personnes", search, add, list, tagRow),
    render,
    // Une saisie ou une recherche en cours : l'écran n'est pas relu par-dessus.
    busy: () => add.open() || (search.matches(":focus") && query !== ""),
  };
}

// NODATA d'abord (les personnes sans entreprise), puis les entreprises du CRM.
export function companiesPanel({ workspace, api, pageId, openAction, crm, unfolded }) {
  let query = "";
  const unfoldedCompanies = new Set(); // NODATA : « nodata »
  const search = searchBox("une entreprise");
  const add = newFiche({ workspace, api, pageId, route: "crm-companies", button: "Nouvelle entreprise", label: "Nom de l'entreprise" });
  const list = el("div", { class: "crm-companies" });
  const tagFilters = tagFilter(() => render(), "entreprises");
  const tagRow = el("div", { class: "crm-tab-tags" });
  search.addEventListener("input", () => ((query = search.value), render()));

  // Une personne d'une entreprise : se déplie sur ses actions en cours.
  function member(p, day) {
    const actions = actionsOf(crm().actions, p.id);
    return personItem({ workspace, person: p, actions, unfolded, render, openAction, aside: urgencyPills(actions, day), shown: openByUrgency(actions), empty: "Aucune action en cours.", projects: crm().projects });
  }

  function node(c, day) {
    const key = c.id ?? "nodata";
    const members = crm().people.filter((p) => (p.company_id ?? null) === c.id);
    const all = uniqueActions(members.flatMap((p) => actionsOf(crm().actions, p.id))); // une action à plusieurs personnes de l'entreprise ne compte qu'une fois
    const isUnfolded = unfoldedCompanies.has(key);
    const fold = () => (isUnfolded ? unfoldedCompanies.delete(key) : unfoldedCompanies.add(key), render());
    return el("div", { class: "crm-company-node" }, [
      el("div", { class: "crm-company-row" }, [
        unfoldButton(isUnfolded, c.title, fold),
        c.id ? el("a", { class: "crm-company-name", href: pageHref(workspace, c.id) }, [c.title]) : el("span", { class: "crm-company-name nodata" }, [c.title]),
        el("span", { class: "crm-company-people" }, [plural(members.length, "personne")]),
        urgencyPills(all, day),
        el("span", { class: "crm-company-open" }, [`${openCount(all)} en cours`]),
      ]),
      ...(isUnfolded ? [el("div", { class: "crm-company-members" }, members.map((p) => member(p, day)))] : []),
    ]);
  }

  function render() {
    const day = today();
    tagRow.replaceChildren(...tagFilters.row(crm().companies));
    const filtered = tagFilters.ticked().size > 0 || query.trim(); // NODATA n'a ni nom à chercher ni tag
    const nodata = filtered ? [] : [{ id: null, title: "NODATA" }];
    list.replaceChildren(...[...nodata, ...filterByTags(filterCompanies(crm().companies, query), tagFilters.ticked())].map((c) => node(c, day)));
  }

  return {
    el: panel("Entreprises", search, add, list, tagRow),
    render,
    busy: () => add.open() || (search.matches(":focus") && query !== ""),
  };
}

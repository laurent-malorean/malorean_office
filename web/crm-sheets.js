// CRM : les fiches. Une personne : son entreprise (« Changer d'entreprise ») et son parcours, ses champs, ses notes,
// ses actions en cours puis terminées (« Nouvelle action »), un avertissement si son e-mail est déjà connu. Une
// entreprise : ses champs, ses notes, ses personnes avec leurs dernières actions (« Nouvelle personne »), ses anciens
// contacts. Une action s'ouvre dans la fenêtre commune (crm-parts.js).

import { pageUrl, workspaceUrl } from "./api-client.js";
import { el, pageHref } from "./dom.js";
import { actionTags, initialStatus, splitActions } from "./crm-model.js";
import { today } from "./dates.js";
import { actionDialog, actionItems, actionOpener, fieldList, nameInput, notesEditor, openActionDialog, send, tagsEditor } from "./crm-parts.js";

const PERSON_FIELDS = [["fonction", "Fonction"], ["email", "E-mail"], ["telephone", "Téléphone"], ["linkedin", "LinkedIn"]];
const COMPANY_FIELDS = [["site", "Site"], ["secteur", "Secteur"], ["adresse", "Adresse"], ["telephone", "Téléphone"]];

// Ce que partagent les deux fiches : la relecture, les champs, les notes, la fenêtre d'une action.
function sheetOf({ container, workspace, pageId, api, route }) {
  const url = pageUrl(workspace, route, pageId);
  const sheet = el("div", { class: "crm-sheet" });
  const dialog = actionDialog();
  container.replaceChildren(sheet, dialog);
  const state = { data: null, render: () => {} };
  const reload = async () => {
    state.data = await api(url);
    state.render();
  };
  const fields = (list) => fieldList(list, state.data.fields,
    (name, value, label) => send(() => api(pageUrl(workspace, "properties", pageId), { method: "PUT", body: { name, value, version: state.data.version } }), `${label} enregistré.`, reload),
    () => state.render());
  const notes = notesEditor({
    workspace, pageId, sheet: () => state.data, redraw: () => state.render(),
    save: (text) => send(() => api(pageUrl(workspace, "crm-notes", pageId), { method: "PUT", body: { notes: text, version: state.data.version } }), "Notes enregistrées.", reload),
  });
  const openAction = actionOpener({ dialog, api, workspace, reload, lists: () => ({ statuses: state.data.statuses, channels: state.data.channels, projects: state.data.projects, people: state.data.crm_people, tags: actionTags(state.data.actions ?? []) }) });
  const tags = () => tagsEditor({
    tags: state.data.tags ?? [], known: actionTags(state.data.crm_people ?? []),
    save: (list) => send(() => api(pageUrl(workspace, "crm-tags", pageId), { method: "PUT", body: { tags: list, version: state.data.version } }), null, reload),
  });
  return { url, sheet, dialog, state, reload, fields, notes, tags, openAction };
}

// --- La fiche d'une personne ---

export async function attachCrmPerson({ container, workspace, pageId, api }) {
  const s = sheetOf({ container, workspace, pageId, api, route: "crm-person" });
  let changing = false; // « Changer d'entreprise » ouvert
  s.state.data = await api(s.url);

  s.state.render = () => {
    const person = s.state.data;
    const { open, closed } = splitActions(person.actions);
    s.sheet.replaceChildren(
      el("p", { class: "crm-company" }, [
        person.company_id ? el("a", { href: pageHref(workspace, person.company_id) }, [person.company]) : el("span", {}, [person.company]),
        " · ",
        el("a", { href: pageHref(workspace, person.crm.id) }, [person.crm.title]),
        " ",
        el("button", { type: "button", class: "kanban-link-button", onclick: () => ((changing = true), s.state.render()) }, ["Changer d'entreprise"]),
      ]),
      ...(changing ? [careerForm(person)] : []),
      ...(person.same_email.length ? [el("p", { class: "crm-warning" }, [
        "Même e-mail que ",
        ...person.same_email.flatMap((p, i) => [...(i ? [", "] : []), el("a", { href: pageHref(workspace, p.id) }, [p.title])]),
        " : doublon possible.",
      ])] : []),
      ...(person.career.length ? [el("section", { class: "crm-section" }, [
        el("h3", {}, ["Parcours"]),
        el("ul", { class: "crm-career" }, person.career.map((step) => el("li", {}, [
          step.company_id ? el("a", { href: pageHref(workspace, step.company_id) }, [step.company]) : step.company,
          ` · ${step.start} → ${step.end}`.trimEnd(),
        ]))),
      ])] : []),
      s.fields(PERSON_FIELDS),
      s.tags(),
      s.notes.section(s.sheet),
      el("div", { class: "crm-actions-head" }, [
        el("h2", {}, ["Actions"]),
        el("button", { type: "button", class: "button primary", "aria-label": "Nouvelle action", onclick: newAction }, ["+ Nouvelle action"]),
      ]),
      actionList("En cours", "crm-open", open, "Aucune action en cours."),
      actionList("Terminées", "crm-closed", closed, "Aucune action terminée."),
    );
  };

  // Changer d'entreprise : la nouvelle (ou NODATA) et la date du changement.
  function careerForm(person) {
    const company = el("select", { class: "crm-input", "aria-label": "Entreprise" }, [
      el("option", { value: "", selected: !person.company_id }, ["NODATA (sans entreprise)"]),
      ...person.companies.map((c) => el("option", { value: c.id, selected: c.id === person.company_id }, [c.title])),
    ]);
    const day = el("input", { class: "crm-input", type: "date", value: today(), "aria-label": "Date du changement" });
    const submit = async () => {
      const ok = await send(() => api(pageUrl(workspace, "crm-career", pageId), { method: "PUT", body: { version: person.version, company: company.value || null, date: day.value } }),
        "Entreprise changée.", s.reload);
      if (ok) (changing = false), s.state.render();
    };
    return el("div", { class: "crm-career-form" }, [
      company,
      day,
      el("button", { type: "button", class: "button primary", "aria-label": "Valider le changement", onclick: submit }, ["Valider"]),
      el("button", { type: "button", class: "button", onclick: () => ((changing = false), s.state.render()) }, ["Annuler"]),
    ]);
  }

  const actionList = (title, kind, actions, empty) =>
    el("section", { class: `crm-section ${kind}` }, [el("h3", {}, [`${title} (${actions.length})`]), actionItems(actions, s.openAction, empty, { projects: s.state.data.projects })]);

  function newAction() {
    const person = { id: pageId, title: s.state.data.title, company: s.state.data.company || "NODATA" };
    const a = { id: null, persons: [person], status: initialStatus(), date: today(), title: "", channel: "", description: "", project_id: null };
    const { statuses, channels, projects, crm_people: people } = s.state.data;
    openActionDialog(s.dialog, a, {
      statuses, channels, projects, people, workspace, searchNotes: (query) => api(workspaceUrl(workspace, `search?q=${encodeURIComponent(query)}`)),
      save: (body) => send(() => api(pageUrl(workspace, "crm-actions", s.state.data.crm.id), { method: "POST", body }), "Action ajoutée.", s.reload),
    });
  }

  s.state.render();
  return {
    // Changée ailleurs (une IA, un autre onglet, Obsidian) : relue, sauf pendant une saisie.
    refresh: async () => {
      if (s.dialog.open || changing || s.notes.editing() || s.sheet.querySelector("input:focus")) return;
      await s.reload();
    },
  };
}

// --- La fiche d'une entreprise ---

export async function attachCrmCompany({ container, workspace, pageId, api }) {
  const s = sheetOf({ container, workspace, pageId, api, route: "crm-company" });
  s.state.data = await api(s.url);
  const newPerson = nameInput({
    workspace, button: "Nouvelle personne", label: "Prénom et nom",
    create: (title) => api(pageUrl(workspace, "crm-people", s.state.data.crm.id), { method: "POST", body: { title, fields: {}, company: pageId } }),
    created: (title) => `« ${title} » ajoutée à ${s.state.data.title}.`,
  });

  const personBlock = (p) =>
    el("div", { class: "crm-company-person" }, [
      el("div", { class: "crm-company-person-head" }, [
        el("a", { class: "crm-company-person-name", href: pageHref(workspace, p.id) }, [p.title]),
        el("span", { class: "crm-person-meta" }, [p.function]),
        el("a", { class: "crm-all-actions", href: pageHref(workspace, p.id) }, [`Toutes les actions (${p.total})`]),
      ]),
      actionItems(p.actions, s.openAction, "Aucune action.", { projects: s.state.data.projects }),
    ]);

  s.state.render = () => {
    const company = s.state.data;
    s.sheet.replaceChildren(
      el("p", { class: "crm-company" }, [el("a", { href: pageHref(workspace, company.crm.id) }, [company.crm.title])]),
      s.fields(COMPANY_FIELDS),
      s.tags(),
      s.notes.section(s.sheet),
      el("div", { class: "crm-actions-head" }, [el("h2", {}, ["Personnes"]), newPerson.button]),
      newPerson.row,
      company.people.length
        ? el("div", { class: "crm-company-people-list" }, company.people.map(personBlock))
        : el("p", { class: "crm-empty" }, ["Aucune personne dans cette entreprise."]),
      ...(company.former.length ? [el("details", { class: "crm-former" }, [
        el("summary", {}, [`Anciennes personnes (${company.former.length})`]),
        ...company.former.map(personBlock),
      ])] : []),
    );
  };

  s.state.render();
  return {
    refresh: async () => {
      if (s.dialog.open || newPerson.open() || s.notes.editing() || s.sheet.querySelector("input:focus")) return;
      await s.reload();
    },
  };
}

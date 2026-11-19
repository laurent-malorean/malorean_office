// CRM : la page d'un CRM (ses personnes, une recherche, « Nouvelle personne ») et la fiche d'une personne (ses champs,
// ses notes, ses actions en cours puis terminées). Une action s'ajoute (« + IN », « + OUT »), se modifie et se supprime
// dans une fenêtre. Chaque geste est envoyé au serveur avec la version de la fiche, puis la fiche est relue : le
// serveur signe l'action, fixe l'entreprise et range les actions. Les règles sans écran sont dans crm-model.js.

import { pageUrl } from "./api-client.js";
import { el, pageHref } from "./dom.js";
import { notify } from "./notify.js";
import { confirmDialog } from "./confirm.js";
import { renderBlocks } from "./render.js";
import { actionLine, filterPeople, initialStatus, isLate, splitActions, today } from "./crm-model.js";

// --- La page du CRM ---

export async function attachCrm({ container, workspace, pageId, api }) {
  const url = pageUrl(workspace, "crm", pageId);
  let crm = await api(url);
  let query = "";
  let adding = false;

  const search = el("input", { class: "crm-search", type: "search", placeholder: "Rechercher une personne", "aria-label": "Rechercher une personne" });
  search.addEventListener("input", () => ((query = search.value), renderList()));
  const addButton = el("button", { type: "button", class: "button primary", onclick: () => ((adding = true), renderAdding()) }, ["Nouvelle personne"]);
  const addRow = el("div", { class: "crm-adding" });
  const list = el("div", { class: "crm-people" });
  container.replaceChildren(el("div", { class: "crm-toolbar" }, [search, addButton]), addRow, list);

  function renderAdding() {
    if (!adding) return addRow.replaceChildren();
    const input = el("input", { class: "crm-input", type: "text", placeholder: "Prénom et nom", "aria-label": "Prénom et nom" });
    const close = () => ((adding = false), renderAdding());
    input.addEventListener("keydown", async (event) => {
      if (event.key === "Escape") close();
      if (event.key !== "Enter" || !input.value.trim()) return;
      event.preventDefault();
      try {
        const person = await api(pageUrl(workspace, "crm-people", pageId), { method: "POST", body: { title: input.value, fields: {} } });
        notify(`« ${person.title} » ajoutée au CRM.`);
        location.hash = pageHref(workspace, person.id);
      } catch (error) {
        notify(error.message, "error");
      }
    });
    addRow.replaceChildren(input);
    input.focus();
  }

  function renderList() {
    const people = filterPeople(crm.people, query);
    if (!crm.people.length) return list.replaceChildren(el("p", { class: "crm-empty" }, ["Aucune personne pour l'instant."]));
    if (!people.length) return list.replaceChildren(el("p", { class: "crm-empty" }, ["Aucune personne ne correspond."]));
    list.replaceChildren(
      ...people.map((p) =>
        el("a", { class: "crm-person", href: pageHref(workspace, p.id) }, [
          el("span", { class: "crm-person-name" }, [p.title]),
          el("span", { class: "crm-person-meta" }, [[p.function, p.company].filter(Boolean).join(" · ")]),
          el("span", { class: `crm-person-latest${p.latest && isLate(p.latest, today()) ? " late" : ""}` }, [p.latest ? actionLine(p.latest) : "Aucune action"]),
        ]),
      ),
    );
  }

  renderList();
  return {
    refresh: async () => {
      crm = await api(url);
      renderList();
    },
  };
}

// --- La fiche d'une personne ---

const FIELDS = [
  ["fonction", "Fonction"],
  ["email", "E-mail"],
  ["telephone", "Téléphone"],
  ["linkedin", "LinkedIn"],
];

export async function attachCrmPerson({ container, workspace, pageId, api }) {
  const url = pageUrl(workspace, "crm-person", pageId);
  const actionsUrl = pageUrl(workspace, "crm-actions", pageId);
  let person = await api(url);
  let editingNotes = false;
  let editing = null; // l'action dans la fenêtre : { index (null : nouvelle), direction, status, date, title, channel, description }

  const sheet = el("div", { class: "crm-sheet" });
  const dialog = el("dialog", { class: "crm-dialog", "aria-label": "Action" });
  container.replaceChildren(sheet, dialog);

  // Un geste envoyé au serveur, puis la fiche relue. Changée ailleurs entre-temps : relue, le geste est à refaire.
  async function send(request, message) {
    try {
      await request();
      if (message) notify(message);
      person = await api(url);
      render();
      return true;
    } catch (error) {
      notify(error.message, "error");
      if (error.status === 409) {
        person = await api(url);
        render();
      }
      return false;
    }
  }

  // --- La fiche ---

  function render() {
    const { open, closed } = splitActions(person.actions);
    sheet.replaceChildren(
      el("p", { class: "crm-company" }, [
        el("span", {}, [person.company]),
        " · ",
        el("a", { href: pageHref(workspace, person.crm.id) }, [person.crm.title]),
      ]),
      el("dl", { class: "crm-fields" }, FIELDS.flatMap(([name, label]) => [el("dt", {}, [label]), el("dd", {}, [fieldValue(name, label)])])),
      notesSection(),
      el("div", { class: "crm-actions-head" }, [
        el("h2", {}, ["Actions"]),
        el("button", { type: "button", class: "button crm-in", "aria-label": "Nouvelle action IN", onclick: () => openAction(null, "IN") }, ["← + IN"]),
        el("button", { type: "button", class: "button crm-out", "aria-label": "Nouvelle action OUT", onclick: () => openAction(null, "OUT") }, ["+ OUT →"]),
      ]),
      actionList("En cours", "crm-open", open),
      actionList("Terminées", "crm-closed", closed),
    );
  }

  function fieldValue(name, label) {
    const value = person.fields[name];
    const button = el("button", { type: "button", class: `crm-field${value ? "" : " empty"}`, "aria-label": label, title: "Cliquer pour modifier" }, [value || "Vide"]);
    button.addEventListener("click", () => {
      const input = el("input", { class: "crm-input", value, "aria-label": label });
      let done = false;
      const finish = async (keep) => {
        if (done) return;
        done = true;
        const text = input.value.trim();
        if (!keep || text === value) return render();
        await send(() => api(pageUrl(workspace, "properties", pageId), { method: "PUT", body: { name, value: text, version: person.version } }), `${label} enregistré.`);
      };
      input.addEventListener("keydown", (event) => {
        if (event.key === "Enter") finish(true);
        else if (event.key === "Escape") finish(false);
      });
      input.addEventListener("blur", () => finish(true));
      button.replaceWith(input);
      input.focus();
    });
    return button;
  }

  function notesSection() {
    const title = el("h2", {}, ["Notes"]);
    if (editingNotes) {
      const input = el("textarea", { class: "crm-textarea", rows: 6, "aria-label": "Notes" });
      input.value = person.notes;
      const save = () => send(() => api(pageUrl(workspace, "crm-notes", pageId), { method: "PUT", body: { notes: input.value, version: person.version } }), "Notes enregistrées.").then((ok) => ok && ((editingNotes = false), render()));
      setTimeout(() => input.focus(), 0);
      return el("section", { class: "crm-section" }, [
        title,
        input,
        el("div", { class: "crm-buttons" }, [
          el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer les notes", onclick: save }, ["Enregistrer"]),
          el("button", { type: "button", class: "button", onclick: () => ((editingNotes = false), render()) }, ["Annuler"]),
        ]),
      ]);
    }
    return el("section", { class: "crm-section" }, [
      el("div", { class: "crm-section-head" }, [
        title,
        el("button", { type: "button", class: "kanban-link-button", "aria-label": "Modifier les notes", onclick: () => ((editingNotes = true), render()) }, ["Modifier"]),
      ]),
      person.notes
        ? el("div", { class: "crm-notes" }, renderBlocks(person.notes_blocks, { workspace, page: { id: pageId } }))
        : el("p", { class: "crm-empty" }, ["Pas de notes."]),
    ]);
  }

  function actionList(title, kind, actions) {
    const day = today();
    return el("section", { class: `crm-section ${kind}` }, [
      el("h3", {}, [`${title} (${actions.length})`]),
      actions.length
        ? el("ul", { class: "crm-action-list" }, actions.map((a) =>
            el("li", {}, [
              el("button", { type: "button", class: `crm-action${isLate(a, day) ? " late" : ""}`, onclick: () => openAction(a) }, [
                el("span", { class: `crm-direction ${a.direction.toLowerCase()}`, "aria-hidden": "true" }, [a.direction === "IN" ? "←" : "→"]),
                el("span", { class: "crm-action-line" }, [actionLine(a)]),
              ]),
            ]),
          ))
        : el("p", { class: "crm-empty" }, [kind === "crm-open" ? "Aucune action en cours." : "Aucune action terminée."]),
    ]);
  }

  // --- La fenêtre d'une action ---

  function openAction(action, direction) {
    editing = action
      ? { ...action }
      : { index: null, direction, status: initialStatus(direction), date: today(), title: "", channel: "", description: "" };
    renderDialog();
    if (!dialog.open) dialog.showModal();
    dialog.querySelector(".crm-action-title").focus();
  }

  function closeAction() {
    editing = null;
    if (dialog.open) dialog.close();
  }

  function renderDialog() {
    const a = editing;
    const isNew = a.index === null;
    const field = (label, control) => el("label", { class: "crm-label" }, [el("span", {}, [label]), control]);
    const status = el("select", { class: "crm-input", "aria-label": "Statut", disabled: isNew && a.direction === "IN" },
      person.statuses.map((s) => el("option", { value: s, selected: s === a.status }, [s])));
    const date = el("input", { class: "crm-input", type: "date", value: a.date, "aria-label": "Date", required: true });
    const channel = el("select", { class: "crm-input", "aria-label": "Canal" },
      [el("option", { value: "" }, ["—"]), ...person.channels.map((c) => el("option", { value: c, selected: c === a.channel }, [c]))]);
    const title = el("input", { class: "crm-input crm-action-title", value: a.title, "aria-label": "Titre de l'action", placeholder: "Ex. : appel pour proposer une démo" });
    const description = el("textarea", { class: "crm-textarea", rows: 5, "aria-label": "Description" });
    description.value = a.description;
    const read = () => Object.assign(a, { status: status.value, date: date.value, channel: channel.value, title: title.value, description: description.value });
    const direction = (d) =>
      el("button", {
        type: "button", class: `crm-toggle ${d.toLowerCase()}${a.direction === d ? " chosen" : ""}`, "aria-pressed": String(a.direction === d),
        onclick: () => {
          read();
          a.direction = d;
          if (isNew) a.status = initialStatus(d);
          renderDialog();
        },
      }, [d === "IN" ? "← IN" : "OUT →"]);
    const save = async () => {
      read();
      if (!a.title.trim()) return title.focus();
      const body = { version: person.version, direction: a.direction, status: a.status, date: a.date, title: a.title, channel: a.channel, description: a.description };
      const ok = await send(
        () => (isNew ? api(actionsUrl, { method: "POST", body }) : api(`${actionsUrl}?index=${a.index}`, { method: "PUT", body })),
        isNew ? "Action ajoutée." : "Action enregistrée.",
      );
      if (ok) closeAction();
    };
    const remove = async () => {
      const confirmed = await confirmDialog({ title: "Supprimer cette action ?", message: `« ${a.title} » sera supprimée.`, confirm: "Supprimer" });
      if (!confirmed) return;
      const query = new URLSearchParams({ index: a.index, version: person.version });
      if (await send(() => api(`${actionsUrl}?${query}`, { method: "DELETE" }), "Action supprimée.")) closeAction();
    };
    title.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), save()));
    dialog.replaceChildren(
      el("div", { class: "crm-dialog-head" }, [
        el("h2", {}, [isNew ? "Nouvelle action" : "Action"]),
        el("button", { type: "button", class: "kanban-icon-button", "aria-label": "Fermer", onclick: closeAction }, ["×"]),
      ]),
      el("div", { class: "crm-toggles", role: "group", "aria-label": "Sens" }, [direction("IN"), direction("OUT")]),
      el("div", { class: "crm-row" }, [field("Statut", status), field("Date", date), field("Canal", channel)]),
      field("Titre", title),
      field("Description", description),
      ...(isNew ? [] : [el("p", { class: "crm-meta" }, [`Saisie par ${a.author || "inconnu"} · entreprise : ${a.company || "NODATA"}`])]),
      el("div", { class: "crm-dialog-foot" }, [
        ...(isNew ? [] : [el("button", { type: "button", class: "button danger", "aria-label": "Supprimer l'action", onclick: remove }, ["Supprimer"])]),
        el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer l'action", onclick: save }, ["Enregistrer"]),
      ]),
    );
  }

  dialog.addEventListener("close", () => (editing = null));
  dialog.addEventListener("click", (event) => event.target === dialog && closeAction()); // clic sur le fond

  render();
  return {
    // Changée ailleurs (une IA, un autre onglet, Obsidian) : relue, sauf pendant une saisie.
    refresh: async () => {
      if (editing || editingNotes || sheet.querySelector("input:focus")) return;
      person = await api(url);
      render();
    },
  };
}

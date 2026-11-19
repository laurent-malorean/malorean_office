// CRM : la page d'un CRM (le Kanban de ses actions, ses personnes, une recherche, « Nouvelle personne ») et la fiche
// d'une personne (ses champs, ses notes, ses actions en cours puis terminées). Une action s'ajoute (« + IN »,
// « + OUT »), se modifie et se supprime dans une fenêtre, commune aux deux écrans ; dans le Kanban, la glisser dans une
// autre colonne change son statut. Chaque geste est envoyé au serveur avec la version de la fiche de la personne, puis
// l'écran est relu : le serveur signe l'action, fixe l'entreprise et range les actions. Les règles sans écran sont
// dans crm-model.js ; les colonnes de cartes et le glisser-déposer, communs avec le Kanban, dans board-view.js.

import { pageUrl } from "./api-client.js";
import { el, pageHref } from "./dom.js";
import { notify } from "./notify.js";
import { confirmDialog } from "./confirm.js";
import { renderBlocks } from "./render.js";
import { cardList, cardTile } from "./board-view.js";
import { actionLine, boardColumns, filterPeople, initialStatus, isLate, splitActions, today } from "./crm-model.js";

// Un geste envoyé au serveur, puis l'écran relu (reload). Changé ailleurs entre-temps (409) : relu aussi, le geste
// est à refaire. Rend true si le geste est fait.
async function send(request, message, reload) {
  try {
    await request();
    if (message) notify(message);
    await reload();
    return true;
  } catch (error) {
    notify(error.message, "error");
    if (error.status === 409) await reload();
    return false;
  }
}

const actionBody = (a) => ({ direction: a.direction, status: a.status, date: a.date, title: a.title, channel: a.channel, description: a.description });

// --- La page du CRM ---

export async function attachCrm({ container, workspace, pageId, api }) {
  const url = pageUrl(workspace, "crm", pageId);
  let crm = await api(url);
  let query = "";
  let adding = false;
  let dragging = null; // l'action glissée dans le Kanban

  const board = el("div", { class: "kanban crm-board", role: "region", "aria-label": "Kanban des actions" });
  const search = el("input", { class: "crm-search", type: "search", placeholder: "Rechercher une personne", "aria-label": "Rechercher une personne" });
  search.addEventListener("input", () => ((query = search.value), renderList()));
  const addButton = el("button", { type: "button", class: "button primary", onclick: () => ((adding = true), renderAdding()) }, ["Nouvelle personne"]);
  const addRow = el("div", { class: "crm-adding" });
  const list = el("div", { class: "crm-people" });
  const dialog = actionDialog();
  container.replaceChildren(
    el("h2", { class: "crm-heading" }, ["Actions"]),
    board,
    el("h2", { class: "crm-heading" }, ["Personnes"]),
    el("div", { class: "crm-toolbar" }, [search, addButton]),
    addRow,
    list,
    dialog,
  );

  const reload = async () => {
    crm = await api(url);
    render();
  };

  function render() {
    renderBoard();
    renderList();
  }

  // Le Kanban des actions : une colonne par statut ; une action lâchée dans une autre colonne en prend le statut.
  function renderBoard() {
    const day = today();
    board.replaceChildren(
      ...boardColumns(crm.actions, day).map(({ status, cards }) =>
        el("section", { class: "kanban-column" }, [
          el("div", { class: "kanban-column-header" }, [
            el("h2", { class: "kanban-column-title" }, [status]),
            el("span", { class: "kanban-count" }, [String(cards.length)]),
          ]),
          cardList(cards.map((a) => actionCard(a, day)), { accepts: () => dragging !== null, onDrop: () => drop(status) }),
        ]),
      ),
    );
  }

  function actionCard(a, day) {
    return cardTile({
      className: `kanban-card crm-card ${a.direction.toLowerCase()}${isLate(a, day) ? " late" : ""}`,
      children: [
        el("div", { class: "crm-card-date" }, [`${a.date} · ${a.direction === "IN" ? "← IN" : "OUT →"}`]),
        el("div", { class: "kanban-card-title crm-card-title" }, [a.title]),
        el("div", { class: "crm-card-person" }, [`${a.person.title} · ${a.company || "NODATA"}`]),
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
    send(() => api(`${pageUrl(workspace, "crm-actions", a.person.id)}?index=${a.index}`, { method: "PUT", body: { ...actionBody(a), status, version: a.version } }),
      `« ${a.title} » : ${status}.`, reload);
  }

  function openAction(a) {
    const actionsUrl = pageUrl(workspace, "crm-actions", a.person.id);
    openActionDialog(dialog, { ...a }, {
      statuses: crm.statuses,
      channels: crm.channels,
      person: a.person,
      workspace,
      save: (body) => send(() => api(`${actionsUrl}?index=${a.index}`, { method: "PUT", body: { ...body, version: a.version } }), "Action enregistrée.", reload),
      remove: () => send(() => api(`${actionsUrl}?${new URLSearchParams({ index: a.index, version: a.version })}`, { method: "DELETE" }), "Action supprimée.", reload),
    });
  }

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

  render();
  return {
    // Changé ailleurs (une IA, un autre onglet, Obsidian) : relu, sauf pendant une saisie ou un glisser.
    refresh: async () => {
      if (dialog.open || dragging || adding || search.matches(":focus") && query) return;
      await reload();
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

  const sheet = el("div", { class: "crm-sheet" });
  const dialog = actionDialog();
  container.replaceChildren(sheet, dialog);

  const reload = async () => {
    person = await api(url);
    render();
  };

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
        await send(() => api(pageUrl(workspace, "properties", pageId), { method: "PUT", body: { name, value: text, version: person.version } }), `${label} enregistré.`, reload);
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
      const save = async () => {
        editingNotes = false;
        const ok = await send(() => api(pageUrl(workspace, "crm-notes", pageId), { method: "PUT", body: { notes: input.value, version: person.version } }), "Notes enregistrées.", reload);
        if (!ok) editingNotes = true;
      };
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

  // Une action existante, ou une nouvelle (action null) dans ce sens.
  function openAction(action, direction) {
    const a = action
      ? { ...action }
      : { index: null, direction, status: initialStatus(direction), date: today(), title: "", channel: "", description: "" };
    const at = `${actionsUrl}?index=${a.index}`;
    openActionDialog(dialog, a, {
      statuses: person.statuses,
      channels: person.channels,
      save: (body) => send(
        () => api(a.index === null ? actionsUrl : at, { method: a.index === null ? "POST" : "PUT", body: { ...body, version: person.version } }),
        a.index === null ? "Action ajoutée." : "Action enregistrée.", reload,
      ),
      remove: () => send(() => api(`${actionsUrl}?${new URLSearchParams({ index: a.index, version: person.version })}`, { method: "DELETE" }), "Action supprimée.", reload),
    });
  }

  render();
  return {
    // Changée ailleurs (une IA, un autre onglet, Obsidian) : relue, sauf pendant une saisie.
    refresh: async () => {
      if (dialog.open || editingNotes || sheet.querySelector("input:focus")) return;
      await reload();
    },
  };
}

// --- La fenêtre d'une action (commune à la fiche personne et au Kanban du CRM) ---

function actionDialog() {
  const dialog = el("dialog", { class: "crm-dialog", "aria-label": "Action" });
  dialog.addEventListener("click", (event) => event.target === dialog && dialog.close()); // clic sur le fond
  return dialog;
}

// a : l'action saisie (index null : nouvelle). save(corps) et remove() l'envoient et rendent true si c'est fait ;
// person et workspace (facultatifs) : un lien vers la fiche de la personne.
function openActionDialog(dialog, a, { statuses, channels, save, remove, person, workspace }) {
  const isNew = a.index === null;
  const close = () => dialog.open && dialog.close();

  function render() {
    const field = (label, control) => el("label", { class: "crm-label" }, [el("span", {}, [label]), control]);
    const status = el("select", { class: "crm-input", "aria-label": "Statut", disabled: isNew && a.direction === "IN" },
      statuses.map((s) => el("option", { value: s, selected: s === a.status }, [s])));
    const date = el("input", { class: "crm-input", type: "date", value: a.date, "aria-label": "Date", required: true });
    const channel = el("select", { class: "crm-input", "aria-label": "Canal" },
      [el("option", { value: "" }, ["—"]), ...channels.map((c) => el("option", { value: c, selected: c === a.channel }, [c]))]);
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
          render();
        },
      }, [d === "IN" ? "← IN" : "OUT →"]);
    const submit = async () => {
      read();
      if (!a.title.trim()) return title.focus();
      if (await save(actionBody(a))) close();
    };
    const confirmRemove = async () => {
      const confirmed = await confirmDialog({ title: "Supprimer cette action ?", message: `« ${a.title} » sera supprimée.`, confirm: "Supprimer" });
      if (confirmed && (await remove())) close();
    };
    title.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), submit()));
    dialog.replaceChildren(
      el("div", { class: "crm-dialog-head" }, [
        el("h2", {}, [isNew ? "Nouvelle action" : "Action"]),
        el("button", { type: "button", class: "kanban-icon-button", "aria-label": "Fermer", onclick: close }, ["×"]),
      ]),
      ...(person ? [el("p", { class: "crm-meta" }, [el("a", { href: pageHref(workspace, person.id), onclick: close }, [person.title])])] : []),
      el("div", { class: "crm-toggles", role: "group", "aria-label": "Sens" }, [direction("IN"), direction("OUT")]),
      el("div", { class: "crm-row" }, [field("Statut", status), field("Date", date), field("Canal", channel)]),
      field("Titre", title),
      field("Description", description),
      ...(isNew ? [] : [el("p", { class: "crm-meta" }, [`Saisie par ${a.author || "inconnu"} · entreprise : ${a.company || "NODATA"}`])]),
      el("div", { class: "crm-dialog-foot" }, [
        ...(isNew ? [] : [el("button", { type: "button", class: "button danger", "aria-label": "Supprimer l'action", onclick: confirmRemove }, ["Supprimer"])]),
        el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer l'action", onclick: submit }, ["Enregistrer"]),
      ]),
    );
  }

  render();
  if (!dialog.open) dialog.showModal();
  dialog.querySelector(".crm-action-title").focus();
}

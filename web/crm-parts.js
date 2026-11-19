// CRM : ce que partagent la page du CRM et les fiches (personne, entreprise). Un geste envoyé puis l'écran relu, une
// liste d'actions, la fenêtre d'une action, un champ modifiable d'un clic, les notes, la saisie d'un nom.

import { pageUrl, workspaceUrl } from "./api-client.js";
import { el, pageHref } from "./dom.js";
import { PROJECT_COLORS } from "./crm-colors.js";
import { dictatable } from "./dictation-button.js";
import { notify } from "./notify.js";
import { confirmDialog } from "./confirm.js";
import { renderBlocks } from "./render.js";
import { checklistsSection, commentsSection } from "./kanban-view.js";
import * as checklists from "./kanban-board.js";
import { actionLine, changeLabel, initialStatus, isDueToday, lateDays, lateLabel, today } from "./crm-model.js";

// Un geste envoyé au serveur, puis l'écran relu (reload). Changé ailleurs entre-temps (409) : relu aussi, le geste
// est à refaire. Rend true si le geste est fait.
export async function send(request, message, reload) {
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

export const actionBody = (a) => ({
  direction: a.direction, status: a.status, date: a.date, title: a.title, channel: a.channel, description: a.description,
  checklists: a.checklists, // sans elles (undefined), celles de l'action restent
  comments: a.comments, // idem : le wiki les signe et les date à l'enregistrement
  project: a.project_id ?? null, // la page de son projet ; null : sans projet (toujours envoyé : une action modifiée garde son projet)
});

// L'étiquette du projet d'une action sur sa carte : un point à la couleur du projet, son nom, un fond léger de cette couleur.
export function projectTag(project) {
  const color = PROJECT_COLORS[project.color] ?? "#9ca3af";
  return el("div", { class: "crm-card-project", style: `--project: ${color}` }, [el("span", { class: "crm-project-dot" }), project.title]);
}

// Une liste d'actions (fiches, personne dépliée du CRM) : un clic en ouvre une (open). empty : sans action.
export function actionItems(actions, open, empty) {
  if (!actions.length) return el("p", { class: "crm-empty" }, [empty]);
  const day = today();
  return el("ul", { class: "crm-action-list" }, actions.map((a) => {
    const late = lateDays(a, day);
    const due = isDueToday(a, day);
    // La ligne garde sa date ; la pastille dit le retard (rouge) ou que c'est pour aujourd'hui (ambre), comme sur les cartes.
    const flag = late
      ? [el("span", { class: "crm-action-badge late" }, [lateLabel(late)])]
      : due ? [el("span", { class: "crm-action-badge today" }, ["À faire aujourd'hui"])] : [];
    return el("li", {}, [
      el("button", { type: "button", class: `crm-action${late ? " late" : ""}${due ? " today" : ""}`, onclick: () => open(a) }, [
        el("span", { class: `crm-direction ${a.direction.toLowerCase()}`, "aria-hidden": "true" }, [a.direction === "IN" ? "←" : "→"]),
        el("span", { class: "crm-action-line" }, [actionLine(a)]),
        ...flag,
      ]),
    ]);
  }));
}

// Ouvrir une action existante dans la fenêtre, la modifier ou l'envoyer à la corbeille, puis relire l'écran.
// lists() : { statuses, channels } de l'écran.
export function actionOpener({ dialog, api, workspace, reload, lists }) {
  return (a) => {
    const url = pageUrl(workspace, "crm-action", a.id);
    openActionDialog(dialog, { ...a }, {
      ...lists(),
      workspace,
      history: () => api(workspaceUrl(workspace, `crm-action-history/${a.id}`)),
      email: a.person && (async () => (await api(workspaceUrl(workspace, `crm-person/${a.person.id}`))).fields.email),
      save: (body) => send(() => api(url, { method: "PUT", body: { ...body, version: a.version } }), "Action enregistrée.", reload),
      remove: () => send(() => api(url, { method: "DELETE" }), "Action envoyée à la corbeille.", reload),
    });
  };
}

// --- La fenêtre d'une action ---

export function actionDialog() {
  const dialog = el("dialog", { class: "crm-dialog", "aria-label": "Action" });
  dialog.addEventListener("click", (event) => event.target === dialog && dialog.close()); // clic sur le fond
  return dialog;
}

// Les champs de la fenêtre d'une action, et read() qui rend à l'action ce qui y est saisi. people : la liste des personnes
// d'une nouvelle action du Kanban (null : pas de liste) ; projects : ceux du CRM (la liste n'apparaît que s'il y en a).
function actionControls(a, { isNew, statuses, channels, people, projects }) {
  const status = el("select", { class: "crm-input", "aria-label": "Statut", disabled: isNew && a.direction === "IN" },
    statuses.map((s) => el("option", { value: s, selected: s === a.status }, [s])));
  const date = el("input", { class: "crm-input", type: "date", value: a.date, "aria-label": "Date", required: true });
  const channel = el("select", { class: "crm-input", "aria-label": "Canal" },
    [el("option", { value: "" }, ["—"]), ...channels.map((c) => el("option", { value: c, selected: c === a.channel }, [c]))]);
  const title = el("input", { class: "crm-input crm-action-title", value: a.title, "aria-label": "Titre de l'action", placeholder: "Ex. : appel pour proposer une démo" });
  const description = el("textarea", { class: "crm-textarea", rows: 8, "aria-label": "Description" });
  description.value = a.description;
  const person = people && el("select", { class: "crm-input", "aria-label": "Personne" }, [
    el("option", { value: "" }, [people.length ? "— Choisir —" : "Aucune personne : créez-en une d'abord"]),
    ...people.map((p) => el("option", { value: p.id, selected: p.id === a.personId }, [p.title])),
  ]);
  // Le projet : un seul, ou « Sans projet ».
  const project = projects.length && el("select", { class: "crm-input", "aria-label": "Projet" }, [
    el("option", { value: "" }, ["Sans projet"]),
    ...projects.map((p) => el("option", { value: p.id, selected: p.id === a.project_id }, [p.title])),
  ]);
  const read = () => Object.assign(a, { status: status.value, date: date.value, channel: channel.value, title: title.value, description: description.value },
    person ? { personId: person.value } : {}, project ? { project_id: project.value || null } : {});
  return { status, date, channel, title, description, person, project, read };
}

// L'historique (statut, date) d'une action : lu à l'ouverture ; absent s'il n'y a rien d'enregistré, et il le dit s'il ne
// peut pas être lu (la fenêtre reste utilisable sans lui).
function historyBlock(history) {
  const block = el("div", { class: "crm-history", hidden: true });
  const show = (children) => (block.replaceChildren(...children), (block.hidden = false));
  history().then((changes) => changes.length && show([
    el("h3", {}, ["Historique"]),
    el("ul", {}, changes.map((c) => el("li", { class: "crm-history-line" }, [
      `${changeLabel(c)} · ${c.author} · ${new Date(c.when).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" })}`,
    ]))),
  ])).catch(() => show([el("p", { class: "crm-meta crm-history-error" }, ["Historique indisponible."])]));
  return block;
}

// Le lien « Copier l'e-mail » de la personne de l'action : caché tant que son e-mail n'est pas lu, et s'il n'y en a pas.
function copyEmail(email) {
  const link = el("button", { type: "button", class: "crm-copy-email", hidden: true }, ["Copier l'e-mail"]);
  email?.().then((address) => {
    if (!address) return;
    link.onclick = () => navigator.clipboard.writeText(address).then(() => notify("E-mail copié."), () => notify("Copie impossible.", "error"));
    link.hidden = false;
  }).catch(() => {}); // sans e-mail lisible, pas de lien : le reste de la fenêtre n'en dépend pas
  return link;
}

const field = (label, control) => el("label", { class: "crm-label" }, [el("span", {}, [label]), control]);

// Le pied de la fenêtre d'une action : « Supprimer » (une action existante) et « Enregistrer ».
const dialogFoot = ({ isNew, confirmRemove, submit }) =>
  el("div", { class: "crm-dialog-foot" }, [
    ...(isNew ? [] : [el("button", { type: "button", class: "button danger", "aria-label": "Supprimer l'action", onclick: confirmRemove }, ["Supprimer"])]),
    el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer l'action", onclick: submit }, ["Enregistrer"]),
  ]);

// Les gestes sur les checklists d'une action (ceux de la carte d'un Kanban) ; again(changement) l'applique puis redessine,
// setEditing(ce qu'on modifie) dit ce qui est en saisie.
function checklistActs(a, again, setEditing) {
  const done = (change) => again(() => (change(), setEditing(null)));
  return {
    edit: (what) => again(() => setEditing(what)),
    addChecklist: (name) => done(() => checklists.addChecklist(a, name)),
    renameChecklist: (k, name) => done(() => checklists.renameChecklist(a, k, name)),
    deleteChecklist: (k) => again(() => checklists.deleteChecklist(a, k)),
    addItem: (k, text) => again(() => checklists.addItem(a, k, text)),
    setDone: (k, n, isDone) => again(() => checklists.setDone(a, k, n, isDone)),
    deleteItem: (k, n) => again(() => checklists.deleteItem(a, k, n)),
    comment: (text) => again(() => checklists.addComment(a, login(), now(), text)), // signé et daté à nouveau par le wiki
    editComment: (n, text) => again(() => checklists.editComment(a, n, text) && setEditing(null)),
    deleteComment: (n) => again(() => checklists.deleteComment(a, n)),
  };
}

const login = () => document.getElementById("session-login").textContent;

// « AAAA-MM-JJ HH:MM », l'heure de l'appareil : seulement pour afficher le commentaire avant son enregistrement.
function now() {
  const d = new Date();
  const two = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}`;
}

// a : l'action saisie (id null : nouvelle). save(corps) et remove() l'envoient et rendent true si c'est fait. Une
// action existante a des liens vers sa page (pièces jointes…) et, dans le Kanban, vers sa personne. people : pour une
// nouvelle action du Kanban, la personne à choisir (a.personId) ; columnStatus : le statut de sa colonne.
export function openActionDialog(dialog, a, { statuses, channels, save, remove, workspace, history = null, email = null, people = null, columnStatus, projects = [] }) {
  const isNew = !a.id;
  let editing = null; // ce qu'on modifie dans les checklists et les commentaires (comme dans la carte d'un Kanban)
  Object.assign(a, { checklists: structuredClone(a.checklists ?? []), comments: structuredClone(a.comments ?? []) }); // modifiés ici, envoyés avec « Enregistrer »
  const close = () => dialog.open && dialog.close();
  const copy = copyEmail(email);
  const historyPart = !isNew && history ? [historyBlock(history)] : []; // sous les boutons : le formulaire et ses boutons restent ensemble

  function draw() {
    const c = actionControls(a, { isNew, statuses, channels, people, projects });
    const direction = (d) =>
      el("button", {
        type: "button", class: `crm-toggle ${d.toLowerCase()}${a.direction === d ? " chosen" : ""}`, "aria-pressed": String(a.direction === d),
        onclick: () => {
          c.read();
          a.direction = d;
          if (isNew) a.status = initialStatus(d, columnStatus);
          draw();
        },
      }, [d === "IN" ? "← IN" : "OUT →"]);
    const submit = async () => {
      c.read();
      checklists.addComment(a, login(), now(), dialog.querySelector(".kanban-comment-input")?.value ?? ""); // un commentaire écrit, pas encore ajouté
      if (c.person && !a.personId) return c.person.focus();
      if (!a.title.trim()) return c.title.focus();
      if (await save(actionBody(a))) close();
    };
    const confirmRemove = async () => {
      const confirmed = await confirmDialog({ title: "Supprimer cette action ?", message: `« ${a.title} » sera supprimée.`, confirm: "Supprimer" });
      if (confirmed && (await remove())) close();
    };
    const act = checklistActs(a, (change) => (c.read(), change(), draw()), (what) => (editing = what)); // le reste du formulaire est gardé
    c.title.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), submit()));
    dialog.replaceChildren(
      el("div", { class: "crm-dialog-head" }, [
        el("h2", {}, [isNew ? "Nouvelle action" : "Action"]),
        el("button", { type: "button", class: "kanban-icon-button", "aria-label": "Fermer", onclick: close }, ["×"]),
      ]),
      ...(isNew ? [] : [el("p", { class: "crm-meta crm-links" }, [
        el("a", { href: pageHref(workspace, a.id), onclick: close }, ["Ouvrir la page de l'action"]),
        ...(a.person ? [" · ", el("a", { href: pageHref(workspace, a.person.id), onclick: close }, [a.person.title]), " ", copy] : []),
      ])]),
      ...(c.person ? [field("Personne", c.person)] : []),
      el("div", { class: "crm-toggles", role: "group", "aria-label": "Sens" }, [direction("IN"), direction("OUT")]),
      el("div", { class: "crm-row" }, [field("Statut", c.status), field("Date", c.date), field("Canal", c.channel)]),
      ...(c.project ? [field("Projet", c.project)] : []),
      field("Titre", c.title),
      field("Description", dictatable(c.description)),
      checklistsSection(a, { editing }, act),
      ...(isNew ? [] : [commentsSection(a, { editing, login: login() }, act)]),
      ...(isNew ? [] : [el("p", { class: "crm-meta" }, [`Saisie par ${a.author || "inconnu"} · entreprise : ${a.company || "NODATA"}`])]),
      dialogFoot({ isNew, confirmRemove, submit }),
      ...historyPart,
    );
  }

  draw();
  if (!dialog.open) dialog.showModal();
  dialog.querySelector(".crm-action-title").focus();
}

// --- Les éléments d'une fiche ---

// Les champs d'une fiche, modifiables d'un clic (des propriétés de sa page) : fields [[nom, libellé]…], values,
// save(nom, valeur, libellé).
export function fieldList(fields, values, save, redraw) {
  return el("dl", { class: "crm-fields" }, fields.flatMap(([name, label]) => [
    el("dt", {}, [label]),
    el("dd", {}, [fieldButton(values[name] || "", label, (text) => save(name, text, label), redraw)]),
  ]));
}

function fieldButton(value, label, save, redraw) {
  const button = el("button", { type: "button", class: `crm-field${value ? "" : " empty"}`, "aria-label": label, title: "Cliquer pour modifier" }, [value || "Vide"]);
  button.addEventListener("click", () => {
    const input = el("input", { class: "crm-input", value, "aria-label": label });
    let done = false;
    const finish = (keep) => {
      if (done) return;
      done = true;
      const text = input.value.trim();
      if (!keep || text === value) return redraw();
      save(text);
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

// Les notes d'une fiche (le texte de sa page), affichées mises en forme ; « Modifier » ouvre leur Markdown. Le
// brouillon est gardé si la fiche est redessinée pendant la saisie. sheet() : { notes, notes_blocks } à jour ;
// save(notes) rend true si c'est enregistré.
export function notesEditor({ workspace, pageId, sheet, save, redraw }) {
  let editing = false;
  let draft = "";
  const section = (container) => {
    const title = el("h2", {}, ["Notes"]);
    if (editing) {
      const focused = document.activeElement?.classList.contains("crm-notes-input");
      const input = el("textarea", { class: "crm-textarea crm-notes-input", rows: 6, "aria-label": "Notes" });
      input.value = draft;
      input.addEventListener("input", () => (draft = input.value));
      const submit = async () => {
        editing = false;
        if (!(await save(draft))) editing = true;
      };
      if (focused || !container.querySelector(".crm-notes-input")) setTimeout(() => input.focus(), 0);
      return el("section", { class: "crm-section" }, [
        title,
        dictatable(input),
        el("div", { class: "crm-buttons" }, [
          el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer les notes", onclick: submit }, ["Enregistrer"]),
          el("button", { type: "button", class: "button", onclick: () => ((editing = false), redraw()) }, ["Annuler"]),
        ]),
      ]);
    }
    const { notes, notes_blocks: blocks } = sheet();
    return el("section", { class: "crm-section" }, [
      el("div", { class: "crm-section-head" }, [
        title,
        el("button", { type: "button", class: "kanban-link-button", "aria-label": "Modifier les notes", onclick: () => ((editing = true), (draft = notes), redraw()) }, ["Modifier"]),
      ]),
      notes ? el("div", { class: "crm-notes" }, renderBlocks(blocks, { workspace, page: { id: pageId } })) : el("p", { class: "crm-empty" }, ["Pas de notes."]),
    ]);
  };
  return { section, editing: () => editing };
}

// Un bouton qui ouvre la saisie d'un nom (nouvelle personne, nouvelle entreprise) ; Entrée crée, Échap ferme.
// create(nom) rend la fiche créée, qu'on ouvre.
// navigate : false pour une fiche qui n'a pas de page à ouvrir (un projet) : onCreated relit alors l'écran.
export function nameInput({ workspace, button, label, create, created, navigate = true, onCreated }) {
  const row = el("div", { class: "crm-adding" });
  const open = () => {
    const input = el("input", { class: "crm-input", type: "text", placeholder: label, "aria-label": label });
    input.addEventListener("keydown", async (event) => {
      if (event.key === "Escape") row.replaceChildren();
      if (event.key !== "Enter" || !input.value.trim()) return;
      event.preventDefault();
      try {
        const page = await create(input.value);
        notify(created(page.title));
        if (navigate) location.hash = pageHref(workspace, page.id);
        else (row.replaceChildren(), await onCreated?.());
      } catch (error) {
        notify(error.message, "error");
      }
    });
    row.replaceChildren(input);
    input.focus();
  };
  return { button: el("button", { type: "button", class: "button primary", onclick: open }, [button]), row, open: () => row.childElementCount > 0 };
}

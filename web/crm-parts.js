// CRM : ce que partagent la page du CRM et les fiches (personne, entreprise). Un geste envoyé puis l'écran relu, une
// liste d'actions, la fenêtre d'une action, un champ modifiable d'un clic, les notes, la saisie d'un nom.

import { pageUrl, workspaceUrl } from "./api-client.js";
import { el, pageHref } from "./dom.js";
import { projectColor } from "./crm-colors.js";
import { colorPalette } from "./crm-palette.js";
import { dictatable } from "./dictation-button.js";
import { settleOnce } from "./inline-edit.js";
import { notify } from "./notify.js";
import { closeModal, modalDialog, openModal } from "./modal.js";
import { confirmDialog } from "./confirm.js";
import { cardGestures } from "./card-gestures.js";
import { editableText } from "./editable-text.js";
import { lineInput } from "./line-input.js";
import { checklistsSection, commentsSection, tagsSection } from "./kanban-view.js";
import * as checklists from "./kanban-board.js";
import { actionLead, isOpen, personLabel } from "./crm-model.js";
import { dueFlag } from "./due.js";
import { duePill } from "./board-view.js";
import { dateTime, today } from "./dates.js";
import { pendingSaves } from "./pending-saves.js";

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
  status: a.status, date: a.date, title: a.title, channel: a.channel, description: a.description,
  checklists: a.checklists, // sans elles (undefined), celles de l'action restent
  comments: a.comments, // idem : le wiki les signe et les date à l'enregistrement
  persons: (a.persons ?? []).map((person) => person.id), // ses personnes, dans l'ordre (aucune : une action sans personne)
  notes: (a.notes ?? []).map((note) => note.title), // les titres de ses notes liées
  project: a.project_id ?? null, // la page de son projet ; null : sans projet (toujours envoyé : une action modifiée garde son projet)
  color: a.color ?? "", // sa couleur, de la palette des projets ; « » : sans couleur
  tags: a.tags ?? [],
});

// L'étiquette du projet d'une action sur sa carte : un point à la couleur du projet, son nom, un fond léger de cette couleur.
export function projectTag(project) {
  const color = projectColor(project.color);
  return el("div", { class: "crm-card-project", style: `--project: ${color}` }, [el("span", { class: "crm-project-dot" }), project.title]);
}

// Une ligne d'action : son début, son projet dans sa couleur (s'il est connu), son titre.
function actionLineOf(a, { withPerson, projects }) {
  const project = projects?.find((p) => p.id === a.project_id);
  const parts = [actionLead(a, { withPerson }), ...(project ? [projectTag(project)] : []), a.title].filter(Boolean);
  return parts.flatMap((part, i) => (i ? [" · ", part] : [part]));
}

// Une liste d'actions (fiches, personne dépliée du CRM) : un clic en ouvre une (open). empty : sans action.
// Le contexte d'une action, ce que l'écran ne dit pas déjà : withPerson, sa personne et son entreprise ; projects (ceux
// du CRM), son projet.
export function actionItems(actions, open, empty, { withPerson = false, projects = null } = {}) {
  if (!actions.length) return el("p", { class: "crm-empty" }, [empty]);
  const day = today();
  return el("ul", { class: "crm-action-list" }, actions.map((a) => {
    const due = dueFlag(a.date, day, !isOpen(a.status));
    // La ligne garde sa date ; la pastille dit le retard (rouge) ou que c'est pour aujourd'hui (ambre), comme sur les cartes.
    const flag = due.kind === "later" ? [] : [duePill(due, "crm-action-badge")];
    return el("li", {}, [
      el("button", { type: "button", class: `crm-action${due.kind === "later" ? "" : ` ${due.kind}`}`, onclick: () => open(a) }, [
        el("span", { class: "crm-action-line" }, actionLineOf(a, { withPerson, projects })),
        ...flag,
      ]),
    ]);
  }));
}

// Ouvrir une action existante dans la fenêtre, la modifier (enregistrée à chaque geste, par la même file qu'une carte de
// Kanban : pending-saves.js) ou l'envoyer à la corbeille, puis relire l'écran. lists() : { statuses, channels } de l'écran.
export function actionOpener({ dialog, api, workspace, reload, lists }) {
  return (a) => {
    const url = pageUrl(workspace, "crm-action", a.id);
    let version = a.version; // celle du dernier enregistrement : le geste suivant part avec elle
    const put = async (body) => {
      try {
        version = (await api(url, { method: "PUT", body: { ...body, version } })).version;
      } catch (error) {
        if (error.status === 409) closeModal(dialog); // changée ailleurs : l'écran est relu, l'action est à rouvrir
        throw error;
      }
    };
    const saves = pendingSaves({
      kept: (error) => notify(`${error.message} Le changement sera enregistré au prochain geste.`, "error"),
      refused: (error) => (notify(error.message, "error"), reload()),
      saved: () => reload(),
    });
    openActionDialog(dialog, { ...a }, {
      ...lists(),
      workspace,
      emails: (persons) => personEmails(api, workspace, persons),
      searchNotes: (query) => api(workspaceUrl(workspace, `search?q=${encodeURIComponent(query)}`)),
      save: (body) => saves.run(() => put(body)),
      remove: () => send(() => api(url, { method: "DELETE" }), "Action envoyée à la corbeille.", reload),
    });
  };
}

// Les e-mails de ces personnes (celles qui en ont un), lus sur leur fiche.
async function personEmails(api, workspace, persons) {
  const read = (person) => api(workspaceUrl(workspace, `crm-person/${person.id}`)).then((sheet) => sheet.fields.email, () => "");
  return (await Promise.all(persons.map(read))).filter(Boolean);
}

// --- La fenêtre d'une action ---

export function actionDialog() {
  const dialog = modalDialog({ class: "crm-dialog", "aria-label": "Action" }, [], () => closeModal(dialog));
  return dialog;
}

// Les champs de la fenêtre d'une action, et read() qui rend à l'action ce qui y est saisi. people : la liste des personnes
// d'une nouvelle action du Kanban (null : pas de liste) ; projects : ceux du CRM (la liste n'apparaît que s'il y en a).
function actionControls(a, { statuses, channels, projects }) {
  const status = el("select", { class: "crm-input", "aria-label": "Statut" },
    statuses.map((s) => el("option", { value: s, selected: s === a.status }, [s])));
  const date = el("input", { class: "crm-input", type: "date", value: a.date, "aria-label": "Date", required: true });
  const channel = el("select", { class: "crm-input", "aria-label": "Canal" },
    [el("option", { value: "" }, ["—"]), ...channels.map((c) => el("option", { value: c, selected: c === a.channel }, [c]))]);
  const title = el("input", { class: "crm-input crm-action-title", value: a.title, "aria-label": "Titre de l'action", placeholder: "Ex. : appel pour proposer une démo" });
  const description = el("textarea", { class: "crm-textarea", rows: 8, "aria-label": "Description" });
  description.value = a.description;
  // Le projet : un seul, ou « Sans projet ».
  const project = projects.length && el("select", { class: "crm-input", "aria-label": "Projet" }, [
    el("option", { value: "" }, ["Sans projet"]),
    ...projects.map((p) => el("option", { value: p.id, selected: p.id === a.project_id }, [p.title])),
  ]);
  const read = () => Object.assign(a, { status: status.value, date: date.value, channel: channel.value, title: title.value, description: description.value },
    project ? { project_id: project.value || null } : {});
  return { status, date, channel, title, description, project, read };
}

// Les notes liées de l'action : chacune cliquable (sa page s'ouvre) avec « × » pour la délier ; « Lier une note » ouvre la recherche de
// notes du workspace. Une note liée dont aucune page ne porte le titre reste liée, sans lien. change(geste) applique le geste à l'action.
function notesSection(a, { workspace, close, change, searchNotes }) {
  const picker = el("div", { class: "crm-note-picker", hidden: true });
  const open = () => {
    const input = el("input", { class: "crm-input", type: "search", "aria-label": "Rechercher une note à lier", placeholder: "Rechercher une note…" });
    const results = el("ul", { class: "crm-note-results" });
    input.addEventListener("input", async () => {
      const found = input.value.trim() ? await searchNotes(input.value.trim()) : [];
      const known = new Set(a.notes.map((n) => n.title.toLowerCase()));
      results.replaceChildren(...found.filter((r) => !known.has(r.title.toLowerCase())).slice(0, 8).map((r) => el("li", {}, [
        el("button", { type: "button", class: "kanban-link-button", onclick: () => change(() => a.notes.push({ title: r.title, page: r.id })) }, [r.title]),
      ])));
    });
    picker.replaceChildren(input, results);
    picker.hidden = false;
    input.focus();
  };
  const row = (note) => el("li", { class: "crm-action-note" }, [
    note.page ? el("a", { href: pageHref(workspace, note.page), onclick: close }, [note.title]) : el("span", { class: "crm-note-missing" }, [note.title]),
    el("button", { type: "button", class: "kanban-icon-button", "aria-label": `Délier ${note.title}`, onclick: () => change(() => (a.notes = a.notes.filter((x) => x !== note))) }, ["×"]),
  ]);
  return el("div", { class: "crm-label crm-notes-linked" }, [
    el("span", {}, ["Notes liées"]),
    el("ul", { class: "crm-action-notes" }, a.notes.map(row)),
    ...(searchNotes ? [el("button", { type: "button", class: "kanban-link-button", onclick: open }, ["+ Lier une note"]), picker] : []),
  ]);
}

// Le lien « Copier les e-mails » des personnes de l'action : caché tant que leurs e-mails ne sont pas lus, et si aucune n'en a.
function copyEmails(emails, persons) {
  const link = el("button", { type: "button", class: "crm-copy-email", hidden: true }, ["Copier les e-mails"]);
  emails?.(persons).then((addresses) => {
    if (!addresses.length) return;
    link.onclick = () => navigator.clipboard.writeText(addresses.join(", ")).then(() => notify("E-mails copiés."), () => notify("Copie impossible.", "error"));
    link.hidden = false;
  }).catch(() => {}); // sans e-mail lisible, pas de lien : le reste de la fenêtre n'en dépend pas
  return link;
}

// Les personnes de l'action : chacune « Nom · Entreprise » (un lien vers sa fiche) avec « × » pour la retirer, et une liste pour en
// ajouter une (celles déjà présentes écartées). change(geste) applique le geste à l'action, redessine et enregistre.
function personsSection(a, { people, workspace, close, change, emails }) {
  const present = new Set(a.persons.map((person) => person.id));
  const choices = (people ?? []).filter((p) => !present.has(p.id));
  const add = choices.length ? el("select", { class: "crm-input", "aria-label": "Ajouter une personne" }, [
    el("option", { value: "" }, ["+ Ajouter une personne"]),
    ...choices.map((p) => el("option", { value: p.id }, [personLabel(p)])),
  ]) : null;
  add?.addEventListener("change", () => {
    const p = choices.find((choice) => choice.id === add.value);
    if (p) change(() => a.persons.push({ id: p.id, title: p.title, company: p.company || "NODATA", company_id: p.company_id ?? null }));
  });
  const row = (person) => el("li", { class: "crm-action-person" }, [
    a.id ? el("a", { href: pageHref(workspace, person.id), onclick: close }, [person.title]) : person.title,
    ` · ${person.company || "NODATA"}`,
    el("button", { type: "button", class: "kanban-icon-button", "aria-label": `Retirer ${person.title}`, onclick: () => change(() => (a.persons = a.persons.filter((x) => x.id !== person.id))) }, ["×"]),
  ]);
  return el("div", { class: "crm-label crm-persons" }, [
    el("span", {}, ["Personnes"]),
    el("ul", { class: "crm-action-persons" }, a.persons.map(row)),
    ...(add ? [add] : []),
    copyEmails(emails, a.persons),
  ]);
}

const field = (label, control) => el("label", { class: "crm-label" }, [el("span", {}, [label]), control]);

// Le pied de la fenêtre d'une action : « Supprimer » pour une action existante (elle s'enregistre à chaque geste),
// « Enregistrer » pour une nouvelle (qui la crée).
const dialogFoot = ({ isNew, confirmRemove, submit }) =>
  el("div", { class: "crm-dialog-foot" }, [isNew
    ? el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer l'action", onclick: submit }, ["Enregistrer"])
    : el("button", { type: "button", class: "button danger", "aria-label": "Supprimer l'action", onclick: confirmRemove }, ["Supprimer"])]);

// Un commentaire écrit dans le panneau mais pas encore ajouté : ajouté à l'action.
const addTypedComment = (dialog, a) => checklists.addComment(a, dateTime(), dialog.querySelector(".kanban-comment-input")?.value ?? "");

// Une action existante s'enregistre à chaque geste, comme une carte de Kanban. read() rend l'action saisie ; un titre
// ou une date vidés reprennent leur valeur (restore). Fermer la fenêtre enregistre ce qui reste (un champ quitté, un
// commentaire écrit mais pas ajouté) ; pause() l'empêche (action envoyée à la corbeille), resume() le rétablit.
function autoSave(dialog, save, read, restore) {
  const a = read();
  const kept = { title: a.title, date: a.date };
  let last = JSON.stringify(actionBody(a)); // le dernier corps envoyé : un geste qui ne change rien n'envoie rien
  let live = true;
  const commit = () => {
    if (!live) return;
    const now = read();
    for (const name of ["title", "date"]) now[name].trim() ? (kept[name] = now[name]) : restore(name, (now[name] = kept[name]));
    const body = actionBody(now);
    if (JSON.stringify(body) !== last) (last = JSON.stringify(body)), save(body);
  };
  dialog.onclose = () => (live && (addTypedComment(dialog, read()), commit()), (live = false));
  return { commit, pause: () => (live = false), resume: () => (live = true) };
}

// Les gestes sur les checklists et les commentaires d'une action (ceux de la carte d'un Kanban, card-gestures.js) ; again(changement)
// l'applique puis redessine, setEditing(ce qu'on modifie) dit ce qui est en saisie.
const checklistActs = (a, again, setEditing) =>
  ({ edit: (what) => again(() => setEditing(what)), ...cardGestures({ target: () => a, apply: again, setEditing }) });

// Supprimer l'action après confirmation : envoyée à la corbeille, rien n'est enregistré en fermant la fenêtre.
async function confirmRemoval(a, remove, auto, close) {
  const confirmed = await confirmDialog({ title: "Supprimer cette action ?", message: `« ${a.title} » sera supprimée.`, confirm: "Supprimer" });
  if (!confirmed) return;
  auto.pause();
  (await remove()) ? close() : auto.resume();
}

// Les champs c de la fenêtre : Entrée dans le titre appelle onEnter ; changer un champ, ou quitter la description,
// appelle commit (rien pour une nouvelle action, qui attend « Enregistrer »).
function listen(c, onEnter, commit) {
  c.title.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), onEnter()));
  for (const control of [c.status, c.date, c.channel, c.project, c.title, c.description].filter(Boolean)) control.addEventListener("change", () => commit());
  c.description.addEventListener("focusout", () => commit()); // un texte dicté ne déclenche pas « change »
}

// a : l'action saisie (id null : nouvelle, créée par « Enregistrer » ; sinon enregistrée à chaque geste). save(corps)
// et remove() l'envoient et rendent true si c'est fait. Une action existante a des liens vers sa page (pièces
// jointes…) et, dans le Kanban, vers sa personne. people : les personnes du CRM, à donner à l'action.
export function openActionDialog(dialog, a, { statuses, channels, save, remove, workspace, emails = null, searchNotes = null, people = null, projects = [], tags = [] }) {
  const isNew = !a.id;
  let editing = null; // ce qu'on modifie dans les checklists et les commentaires (comme dans la carte d'un Kanban)
  Object.assign(a, { persons: [...(a.persons ?? [])], notes: [...(a.notes ?? [])], tags: [...(a.tags ?? [])], checklists: structuredClone(a.checklists ?? []), comments: structuredClone(a.comments ?? []) }); // modifiés ici, puis envoyés
  let c = null; // les champs affichés
  let auto = { commit: () => {}, pause: () => {}, resume: () => {} }; // une nouvelle action ne s'enregistre pas d'elle-même
  const close = () => closeModal(dialog);

  function draw() {
    c = actionControls(a, { statuses, channels, projects });
    const color = colorPalette({ label: "Couleur de l'action", chosen: a.color ?? "", withNone: true, pick: (picked) => (c.read(), (a.color = picked), draw(), auto.commit()) });
    const submit = async () => {
      addTypedComment(dialog, c.read());
      if (!a.title.trim()) return c.title.focus();
      if (await save(actionBody(a))) close();
    };
    const confirmRemove = () => confirmRemoval(a, remove, auto, close);
    const again = (change) => (c.read(), change(), draw(), auto.commit()); // le reste du formulaire est gardé
    const act = checklistActs(a, again, (what) => (editing = what));
    listen(c, () => (isNew ? submit() : auto.commit()), () => auto.commit()); // auto lu au geste : il est posé après le premier dessin
    dialog.replaceChildren(
      el("div", { class: "crm-dialog-head" }, [
        el("h2", {}, [isNew ? "Nouvelle action" : "Action"]),
        el("button", { type: "button", class: "kanban-icon-button", "aria-label": "Fermer", onclick: close }, ["×"]),
      ]),
      ...(isNew ? [] : [el("p", { class: "crm-meta crm-links" }, [el("a", { href: pageHref(workspace, a.id), onclick: close }, ["Ouvrir la page de l'action"])])]),
      personsSection(a, { people, workspace, close, change: again, emails }),
      el("div", { class: "crm-row" }, [field("Statut", c.status), field("Date", c.date), field("Canal", c.channel)]),
      ...(c.project ? [field("Projet", c.project)] : []),
      el("div", { class: "crm-label" }, [el("span", {}, ["Couleur"]), color]),
      field("Titre", c.title),
      field("Description", dictatable(c.description)),
      tagsSection(a, { editing, known: tags }, act),
      checklistsSection(a, { editing }, act),
      notesSection(a, { workspace, close, change: again, searchNotes }),
      ...(isNew ? [] : [commentsSection(a, { editing }, act)]),
      dialogFoot({ isNew, confirmRemove, submit }),
    );
    if (editing === "tag") dialog.querySelector(".kanban-tag-input").focus(); // le champ reste ouvert : le tag suivant
  }

  draw();
  dialog.onclose = null;
  if (!isNew) auto = autoSave(dialog, save, () => c.read(), (name, value) => (c[name].value = value));
  openModal(dialog);
  dialog.querySelector(".crm-action-title").focus();
}

// --- Les éléments d'une fiche ---

// Les tags d'une fiche (le CRM, une entreprise, une personne, un projet) : ceux qu'elle porte (retirables) et un champ pour en ajouter
// (Entrée : le suivant). known : les tags proposés ; save(tags) enregistre la liste complète voulue.
export function tagsEditor({ tags, known, save }) {
  const target = { tags: [...tags] };
  const holder = el("div", { class: "crm-fiche-tags" });
  let editing = null;
  const again = (change) => {
    const before = JSON.stringify(target.tags);
    const done = change();
    draw();
    if (JSON.stringify(target.tags) !== before) save([...target.tags]);
    return done;
  };
  const act = { edit: (what) => again(() => ((editing = what), true)), ...cardGestures({ target: () => target, apply: again, setEditing: (what) => (editing = what) }) };
  function draw() {
    holder.replaceChildren(tagsSection(target, { editing, known }, act));
    if (editing === "tag") holder.querySelector(".kanban-tag-input")?.focus();
  }
  draw();
  return holder;
}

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
    settleOnce(input, (keep) => {
      const text = input.value.trim();
      if (!keep || text === value) return redraw();
      save(text);
    });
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
    const focused = document.activeElement?.classList.contains("crm-notes-input");
    const { notes, notes_blocks: blocks } = sheet();
    const shown = editableText({
      style: "crm", title: "Notes", noun: "les notes", text: notes, blocks, workspace, page: { id: pageId }, empty: "Pas de notes.",
      editing, draft, onDraft: (text) => (draft = text),
      onEdit: () => ((editing = true), (draft = notes), redraw()),
      onSave: async (text) => {
        editing = false;
        if (!(await save(text))) editing = true;
      },
      onCancel: () => ((editing = false), redraw()),
    });
    if (editing && (focused || !container.querySelector(".crm-notes-input"))) setTimeout(() => shown.querySelector("textarea").focus(), 0);
    return shown;
  };
  return { section, editing: () => editing };
}

// Un bouton qui ouvre la saisie d'un nom (nouvelle personne, nouvelle entreprise) ; Entrée crée, Échap ferme.
// create(nom) rend la fiche créée, qu'on ouvre.
// navigate : false pour une fiche qui n'a pas de page à ouvrir (un projet) : onCreated relit alors l'écran.
export function nameInput({ workspace, button, label, create, created, navigate = true, onCreated }) {
  const row = el("div", { class: "crm-adding" });
  const open = () => {
    const input = lineInput({
      className: "crm-input", label, onEscape: () => row.replaceChildren(),
      onEnter: async (text) => {
        try {
          const page = await create(text);
          notify(created(page.title));
          if (navigate) location.hash = pageHref(workspace, page.id);
          else (row.replaceChildren(), await onCreated?.());
        } catch (error) {
          notify(error.message, "error");
        }
      },
    });
    row.replaceChildren(input);
    input.focus();
  };
  return { button: el("button", { type: "button", class: "button primary", onclick: open }, [button]), row, open: () => row.childElementCount > 0 };
}

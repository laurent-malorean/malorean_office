// Les parties de la fenêtre d'une action du CRM (tags, checklists, commentaires) et le renommage sur place d'une étape,
// construites à partir de l'état (ui), sans rien modifier : chaque geste appelle une action (act) de l'écran (crm-parts.js).
//
// ui : { login, editing, known }.
//
// ui.editing : ce qu'on modifie : ["item", k], ["checklist"], ["checklist-name", k], ["comment", n], ou « tag ».

import { dictatable } from "./dictation-button.js";
import { settleOnce } from "./inline-edit.js";
import { lineInput } from "./line-input.js";
import { el } from "./dom.js";
import { commentParts } from "./comment-links.js";
import { config } from "./config.js";
import { progress, tagColor } from "./kanban-board.js";

// Un titre remplacé sur place par sa saisie : Entrée ou sortie du champ valide, Échap annule.
export function renameInPlace(title, value, onRename, onCancel) {
  const input = el("input", { class: "kanban-inline kanban-column-input", "aria-label": "Titre de la colonne", value });
  settleOnce(input, (keep) => (keep ? onRename(input.value) : onCancel()));
  title.replaceWith(input);
  input.focus();
  input.select();
}

// Une saisie sur une ligne : Entrée valide (et reste ouverte si keepOpen), Échap ferme.
function inlineInput({ label, value = "", onEnter, onClose, keepOpen }) {
  let closed = false;
  const close = () => {
    if (closed) return;
    closed = true;
    onClose();
  };
  const input = lineInput({
    className: "kanban-inline", label, value, stopEscape: true, // dans la fenêtre d'une carte : seule la saisie se ferme
    onEnter: (text, field) => {
      if (!keepOpen) closed = true;
      field.value = "";
      onEnter(text);
    },
    onEscape: close,
  });
  input.addEventListener("blur", () => setTimeout(() => !input.isConnected || document.activeElement === input || close(), 0));
  return input;
}

function withFocus(input) {
  input.classList.add("kanban-focus");
  return input;
}

// Un tag : un mot court, à la couleur tirée de son nom. pressed / onclick : un bouton de filtre ; onRemove : un « × » pour le retirer.
export function tagChip(name, { pressed, onclick, onRemove } = {}) {
  const className = `kanban-tag color-${tagColor(name, config.colors)}`;
  if (onclick) return el("button", { type: "button", class: `${className} kanban-tag-button`, "aria-pressed": String(pressed), onclick }, [name]);
  const remove = onRemove && el("button", { type: "button", class: "kanban-tag-remove", "aria-label": `Retirer le tag ${name}`, onclick: onRemove }, ["×"]);
  return el("span", { class: className }, remove ? [name, remove] : [name]);
}

// Les tags d'une carte ou d'une action : ceux qu'elle porte (retirables) et un champ pour en ajouter, qui propose les tags
// connus (known : ceux du CRM) ; editing : « tag » quand le champ est en saisie.
export function tagsSection(c, ui, act) {
  const input = el("input", { class: `kanban-tag-input${ui.editing === "tag" ? " kanban-focus" : ""}`, "aria-label": "Ajouter un tag", placeholder: "Ajouter un tag…", list: "kanban-tag-options" });
  input.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), act.addTag(input.value)));
  return el("section", { class: "kanban-section" }, [
    el("h3", { class: "kanban-section-title" }, ["Tags"]),
    el("div", { class: "kanban-tags" }, (c.tags ?? []).map((name) => tagChip(name, { onRemove: () => act.removeTag(name) }))),
    input,
    el("datalist", { id: "kanban-tag-options" }, ui.known.map((name) => el("option", { value: name }))),
  ]);
}

const editingIs = (ui, kind, index) => Array.isArray(ui.editing) && ui.editing[0] === kind && (index === undefined || ui.editing[1] === index);

// Checklists : une ou plusieurs, chacune avec son avancement.
export function checklistsSection(c, ui, act) {
  const list = c.checklists.map((checklist, k) => {
    const { percent } = progress(checklist);
    const name = el("span", { class: "kanban-checklist-name", title: "Cliquer pour renommer" }, [checklist.name]);
    name.addEventListener("click", () => act.edit(["checklist-name", k]));
    const items = checklist.items.map((item, n) =>
      el("div", { class: `kanban-item${item.done ? " done" : ""}` }, [
        el("label", {}, [
          el("input", { type: "checkbox", checked: item.done, onchange: (event) => act.setDone(k, n, event.target.checked) }),
          item.text,
        ]),
        el("button", { type: "button", class: "kanban-icon-button", "aria-label": `Supprimer « ${item.text} »`, onclick: () => act.deleteItem(k, n) }, ["×"]),
      ]),
    );
    return el("div", { class: "kanban-checklist" }, [
      el("div", { class: "kanban-checklist-head" }, [
        editingIs(ui, "checklist-name", k)
          ? withFocus(inlineInput({ label: "Nom de la checklist", value: checklist.name, keepOpen: false,
              onEnter: (text) => act.renameChecklist(k, text), onClose: () => act.edit(null) }))
          : name,
        el("span", { class: "kanban-progress" }, [`${percent} %`]),
        el("button", { type: "button", class: "kanban-icon-button", "aria-label": `Supprimer la checklist « ${checklist.name} »`, onclick: () => act.deleteChecklist(k) }, ["×"]),
      ]),
      el("div", { class: "kanban-progress-bar" }, [el("span", { style: `width: ${percent}%` })]),
      ...items,
      editingIs(ui, "item", k)
        ? withFocus(inlineInput({ label: "Nouvel élément", keepOpen: true, onEnter: (text) => act.addItem(k, text), onClose: () => act.edit(null) }))
        : el("button", { type: "button", class: "kanban-add-item", "aria-label": "Ajouter un élément", onclick: () => act.edit(["item", k]) }, ["+ Ajouter un élément"]),
    ]);
  });
  return el("section", { class: "kanban-section" }, [
    el("h3", { class: "kanban-section-title" }, ["Checklists"]),
    ...list,
    editingIs(ui, "checklist")
      ? withFocus(inlineInput({ label: "Nom de la checklist", keepOpen: false, onEnter: act.addChecklist, onClose: () => act.edit(null) }))
      : el("button", { type: "button", class: "button", "aria-label": "Ajouter une checklist", onclick: () => act.edit(["checklist"]) }, ["+ Ajouter une checklist"]),
  ]);
}

// Une partie d'un commentaire : un lien s'ouvre dans un nouvel onglet, le texte reste tel qu'écrit.
const commentPart = ({ text, href }) =>
  href ? el("a", { class: "link-external", href, target: "_blank", rel: "noopener noreferrer" }, [text]) : text;

// Commentaires : du plus récent au plus ancien ; on modifie ou supprime les siens.
export function commentsSection(c, ui, act) {
  const input = el("textarea", { class: "kanban-comment-input", "aria-label": "Écrire un commentaire", placeholder: "Écrire un commentaire…", rows: 2 });
  const comments = c.comments.map((comment, n) => ({ comment, n })).reverse().map(({ comment, n }) => {
    if (editingIs(ui, "comment", n)) {
      const text = el("textarea", { class: "kanban-focus", "aria-label": "Commentaire", rows: 3 });
      text.value = comment.text;
      return el("div", { class: "kanban-comment" }, [
        dictatable(text),
        el("div", { class: "kanban-actions" }, [
          el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer le commentaire", onclick: () => act.editComment(n, text.value) }, ["Enregistrer"]),
          el("button", { type: "button", class: "button", onclick: () => act.edit(null) }, ["Annuler"]),
        ]),
      ]);
    }
    return el("div", { class: "kanban-comment" }, [
      el("div", { class: "kanban-comment-meta" }, [
        el("span", { class: "kanban-comment-author" }, [comment.author]),
        el("span", { class: "kanban-comment-date" }, [comment.date]),
        ...(comment.author === ui.login
          ? [
              el("button", { type: "button", class: "kanban-link-button", "aria-label": "Modifier le commentaire", onclick: () => act.edit(["comment", n]) }, ["Modifier"]),
              el("button", { type: "button", class: "kanban-link-button", "aria-label": "Supprimer le commentaire", onclick: () => act.deleteComment(n) }, ["Supprimer"]),
            ]
          : []),
      ]),
      el("div", { class: "kanban-comment-text" }, commentParts(comment.text).map(commentPart)),
    ]);
  });
  return el("section", { class: "kanban-section" }, [
    el("h3", { class: "kanban-section-title" }, ["Commentaires"]),
    dictatable(input),
    el("div", { class: "kanban-actions" }, [
      el("button", { type: "button", class: "button primary", "aria-label": "Commenter", onclick: () => act.comment(input.value) }, ["Commenter"]),
    ]),
    ...comments,
  ]);
}

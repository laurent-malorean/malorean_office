// Un texte en Markdown affiché mis en forme, qu'on modifie : « Modifier » ouvre une zone de texte (avec la dictée),
// « Enregistrer » le valide, « Annuler » le laisse. Commun à la description d'une carte de Kanban et aux notes d'une fiche du
// CRM, qui ne diffèrent que par leur style et par ce qui garde l'état (editing, draft).

import { dictatable } from "./dictation-button.js";
import { el } from "./dom.js";
import { renderBlocks } from "./render.js";

const STYLES = {
  kanban: { section: "kanban-section", head: "kanban-section-head", tag: "h3", title: "kanban-section-title", edit: "button", input: "kanban-description-input kanban-focus", view: "kanban-description", empty: "empty", actions: "kanban-actions" },
  crm: { section: "crm-section", head: "crm-section-head", tag: "h2", title: "", edit: "kanban-link-button", input: "crm-textarea crm-notes-input", view: "crm-notes", empty: "crm-empty", actions: "crm-buttons" },
};

// style : « kanban » ou « crm » ; title : « Notes » ; noun : « les notes » (pour « Modifier les notes ») ; text et blocks : le
// texte et sa mise en forme ; page : la page d'où partent ses liens relatifs ; editing : la zone de texte est ouverte, avec
// draft ; onDraft(texte) : à chaque frappe ; onEdit(), onSave(texte), onCancel().
export function editableText({ style, title, noun, text, blocks, workspace, page, empty, editing, draft = text, onEdit, onDraft, onSave, onCancel }) {
  const css = STYLES[style];
  const heading = el(css.tag, css.title ? { class: css.title } : {}, [title]);
  if (editing) {
    const input = el("textarea", { class: css.input, rows: 6, "aria-label": title });
    input.value = draft;
    if (onDraft) input.addEventListener("input", () => onDraft(input.value));
    return el("section", { class: css.section }, [
      heading,
      dictatable(input),
      el("div", { class: css.actions }, [
        el("button", { type: "button", class: "button primary", "aria-label": `Enregistrer ${noun}`, onclick: () => onSave(input.value) }, ["Enregistrer"]),
        el("button", { type: "button", class: "button", onclick: onCancel }, ["Annuler"]),
      ]),
    ]);
  }
  const shown = blocks?.length
    ? renderBlocks(blocks, { workspace, ...(page ? { page } : {}) })
    : text ? [el("p", {}, [text])] : [el("p", { class: css.empty }, [empty])];
  return el("section", { class: css.section }, [
    el("div", { class: css.head }, [heading, el("button", { type: "button", class: css.edit, "aria-label": `Modifier ${noun}`, onclick: onEdit }, ["Modifier"])]),
    el("div", { class: css.view }, shown),
  ]);
}

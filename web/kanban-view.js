// Kanban : l'affichage. Construit le tableau et la carte ouverte à partir de l'état (ui), sans rien modifier : chaque
// geste appelle une action (act) de l'écran (kanban.js), qui change le modèle et enregistre.
//
// ui : { columns, workspace, login, addingCardTo, addingColumn, opened, editing, card }.

import { el } from "./dom.js";
import { colorLabel, config } from "./config.js";
import { renderBlocks } from "./render.js";
import { cardProgress, progress } from "./kanban-board.js";

// Les couleurs des canevas Obsidian, données par le serveur (config.js).
const colors = () => config.colors.map((color) => [color, colorLabel(color)]);

// --- Le tableau ---

export function renderBoard(board, ui, act) {
  board.replaceChildren(
    ...ui.columns.map((column, i) => renderColumn(board, column, i, ui, act)),
    ui.addingColumn
      ? inlineInput({ label: "Titre de la colonne", onEnter: act.addColumn, onClose: act.stopAddingColumn, keepOpen: false })
      : el("button", { type: "button", class: "kanban-add-column", "aria-label": "Ajouter une colonne", onclick: act.startAddingColumn }, ["+ Ajouter une colonne"]),
  );
  board.querySelector(".kanban-inline")?.focus();
}

function renderColumn(board, column, i, ui, act) {
  const title = el("h2", { class: "kanban-column-title", tabindex: "0", title: "Cliquer pour renommer" }, [column.title]);
  title.addEventListener("click", () => renameInPlace(title, column.title, (text) => act.renameColumn(i, text), act.redraw));
  const header = el("div", { class: "kanban-column-header", draggable: "true" }, [
    title,
    el("span", { class: "kanban-count" }, [String(column.cards.length)]),
    el("button", { type: "button", class: "kanban-icon-button", "aria-label": "Supprimer la colonne", title: "Supprimer la colonne", onclick: () => act.deleteColumn(i) }, ["×"]),
  ]);
  header.addEventListener("dragstart", (event) => {
    act.startDrag({ kind: "column", index: i });
    event.dataTransfer.setData("text/plain", column.title);
    event.dataTransfer.effectAllowed = "move";
  });
  const cards = el("div", { class: "kanban-cards" }, column.cards.map((card, j) => renderCardTile(card, i, j, act)));
  cards.addEventListener("dragover", (event) => {
    if (!act.isDragging("card")) return;
    event.preventDefault();
    event.stopPropagation();
  });
  cards.addEventListener("drop", (event) => {
    if (!act.isDragging("card")) return;
    event.preventDefault();
    event.stopPropagation();
    act.dropCard(i, insertionIndex(cards, ".kanban-card", event.clientY, "y"));
  });
  const section = el("section", { class: "kanban-column", "data-index": i }, [
    header,
    cards,
    ui.addingCardTo === i
      ? inlineInput({ label: "Titre de la carte", onEnter: (text) => act.addCard(i, text), onClose: act.stopAddingCard, keepOpen: true })
      : el("button", { type: "button", class: "kanban-add-card", "aria-label": "Ajouter une carte", onclick: () => act.startAddingCard(i) }, ["+ Ajouter une carte"]),
  ]);
  section.addEventListener("dragover", (event) => {
    if (act.isDragging("column")) event.preventDefault();
  });
  section.addEventListener("drop", (event) => {
    if (!act.isDragging("column")) return;
    event.preventDefault();
    act.dropColumn(insertionIndex(board, ".kanban-column", event.clientX, "x"));
  });
  return section;
}

function renderCardTile(card, i, j, act) {
  const { done, total } = cardProgress(card);
  const badges = [
    card.description ? el("span", { class: "kanban-badge kanban-badge-description", title: "Cette carte a une description" }, ["≡"]) : null,
    total ? el("span", { class: `kanban-badge kanban-badge-checklist${done === total ? " complete" : ""}`, title: "Checklists" }, [`${done}/${total}`]) : null,
    card.comments.length ? el("span", { class: "kanban-badge kanban-badge-comments", title: "Commentaires" }, [String(card.comments.length)]) : null,
  ].filter(Boolean);
  const tile = el("article", { class: `kanban-card${card.color ? ` color-${card.color}` : ""}`, draggable: "true", tabindex: "0" }, [
    el("div", { class: "kanban-card-title" }, [card.title]),
    ...(badges.length ? [el("div", { class: "kanban-badges" }, badges)] : []),
  ]);
  tile.addEventListener("click", () => act.openCard(i, j));
  tile.addEventListener("keydown", (event) => event.key === "Enter" && act.openCard(i, j));
  tile.addEventListener("dragstart", (event) => {
    act.startDrag({ kind: "card", column: i, index: j });
    event.dataTransfer.setData("text/plain", card.title);
    event.dataTransfer.effectAllowed = "move";
    tile.classList.add("dragging");
  });
  tile.addEventListener("dragend", () => tile.classList.remove("dragging"));
  return tile;
}

// La place où déposer : avant le premier élément dont le milieu est après le pointeur.
function insertionIndex(parent, selector, position, axis) {
  const items = [...parent.querySelectorAll(`:scope > ${selector}`)].filter((item) => !item.classList.contains("dragging"));
  const index = items.findIndex((item) => {
    const box = item.getBoundingClientRect();
    return axis === "y" ? position < box.top + box.height / 2 : position < box.left + box.width / 2;
  });
  return index < 0 ? items.length : index;
}

// Un titre remplacé sur place par sa saisie : Entrée ou sortie du champ valide, Échap annule.
function renameInPlace(title, value, onRename, onCancel) {
  const input = el("input", { class: "kanban-inline kanban-column-input", "aria-label": "Titre de la colonne", value });
  let done = false;
  const finish = (keep) => {
    if (done) return;
    done = true;
    keep ? onRename(input.value) : onCancel();
  };
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") finish(true);
    else if (event.key === "Escape") finish(false);
  });
  input.addEventListener("blur", () => finish(true));
  title.replaceWith(input);
  input.focus();
  input.select();
}

// Une saisie sur une ligne : Entrée valide (et reste ouverte si keepOpen), Échap ferme.
function inlineInput({ label, value = "", onEnter, onClose, keepOpen }) {
  const input = el("input", { class: "kanban-inline", "aria-label": label, placeholder: label, value });
  let closed = false;
  const close = () => {
    if (closed) return;
    closed = true;
    onClose();
  };
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && input.value.trim()) {
      event.preventDefault();
      const text = input.value.trim();
      if (!keepOpen) closed = true;
      input.value = "";
      onEnter(text);
    } else if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation(); // dans la fenêtre d'une carte : seule la saisie se ferme
      close();
    }
  });
  input.addEventListener("blur", () => setTimeout(() => !input.isConnected || document.activeElement === input || close(), 0));
  return input;
}

function withFocus(input) {
  input.classList.add("kanban-focus");
  return input;
}

// --- La carte ouverte ---

// ui.editing : ce qu'on modifie dans la carte : « description », ["item", k], ["checklist"], ["checklist-name", k],
// ["comment", n] ; act.edit(ce qu'on modifie) l'ouvre, act.edit(null) le ferme.
export function renderCardDialog(dialog, ui, act) {
  const c = ui.card;
  const title = el("input", { class: "kanban-dialog-title", "aria-label": "Titre de la carte", value: c.title });
  title.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), act.renameCard(title.value)));
  title.addEventListener("blur", () => act.renameCard(title.value));
  dialog.replaceChildren(
    el("div", { class: "kanban-dialog-head" }, [
      title,
      el("button", { type: "button", class: "kanban-icon-button", "aria-label": "Fermer", onclick: act.closeCard }, ["×"]),
    ]),
    el("div", { class: "kanban-colors", role: "group", "aria-label": "Couleur" }, [
      ...colors().map(([color, label]) =>
        el("button", { type: "button", class: `kanban-color${c.color === color ? " chosen" : ""}`, "aria-label": label, title: label, onclick: () => act.setColor(color) }, [
          el("span", { class: `swatch color-${color}`, "aria-hidden": "true" }),
        ]),
      ),
      el("button", { type: "button", class: `kanban-color${c.color ? "" : " chosen"}`, "aria-label": "Sans couleur", title: "Sans couleur", onclick: () => act.setColor("") }, [
        el("span", { class: "swatch", "aria-hidden": "true" }),
      ]),
    ]),
    descriptionSection(c, ui, act),
    checklistsSection(c, ui, act),
    commentsSection(c, ui, act),
    el("div", { class: "kanban-dialog-foot" }, [
      el("button", { type: "button", class: "button danger", "aria-label": "Supprimer la carte", onclick: act.deleteCard }, ["Supprimer la carte"]),
    ]),
  );
  dialog.querySelector(".kanban-focus")?.focus();
}

const editingIs = (ui, kind, index) => Array.isArray(ui.editing) && ui.editing[0] === kind && (index === undefined || ui.editing[1] === index);

// Description (en haut) : affichée mise en forme ; « Modifier » ouvre son Markdown.
function descriptionSection(c, ui, act) {
  const heading = el("h3", { class: "kanban-section-title" }, ["Description"]);
  if (ui.editing === "description") {
    const input = el("textarea", { class: "kanban-description-input kanban-focus", "aria-label": "Description", rows: 6 });
    input.value = c.description;
    return el("section", { class: "kanban-section" }, [
      heading,
      input,
      el("div", { class: "kanban-actions" }, [
        el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer la description", onclick: () => act.setDescription(input.value) }, ["Enregistrer"]),
        el("button", { type: "button", class: "button", onclick: () => act.edit(null) }, ["Annuler"]),
      ]),
    ]);
  }
  const shown = c.description_blocks?.length
    ? renderBlocks(c.description_blocks, { workspace: ui.workspace })
    : c.description
      ? [el("p", {}, [c.description])]
      : [el("p", { class: "empty" }, ["Aucune description."])];
  return el("section", { class: "kanban-section" }, [
    el("div", { class: "kanban-section-head" }, [
      heading,
      el("button", { type: "button", class: "button", "aria-label": "Modifier la description", onclick: () => act.edit("description") }, ["Modifier"]),
    ]),
    el("div", { class: "kanban-description" }, shown),
  ]);
}

// Checklists : une ou plusieurs, chacune avec son avancement.
function checklistsSection(c, ui, act) {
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

// Commentaires : du plus récent au plus ancien ; on modifie ou supprime les siens.
function commentsSection(c, ui, act) {
  const input = el("textarea", { class: "kanban-comment-input", "aria-label": "Écrire un commentaire", placeholder: "Écrire un commentaire…", rows: 2 });
  const comments = c.comments.map((comment, n) => ({ comment, n })).reverse().map(({ comment, n }) => {
    if (editingIs(ui, "comment", n)) {
      const text = el("textarea", { class: "kanban-focus", "aria-label": "Commentaire", rows: 3 });
      text.value = comment.text;
      return el("div", { class: "kanban-comment" }, [
        text,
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
      el("div", { class: "kanban-comment-text" }, [comment.text]),
    ]);
  });
  return el("section", { class: "kanban-section" }, [
    el("h3", { class: "kanban-section-title" }, ["Commentaires"]),
    input,
    el("div", { class: "kanban-actions" }, [
      el("button", { type: "button", class: "button primary", "aria-label": "Commenter", onclick: () => act.comment(input.value) }, ["Commenter"]),
    ]),
    ...comments,
  ]);
}

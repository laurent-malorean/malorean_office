// Tableau Kanban, comme Trello : des colonnes de cartes, glissées d'une colonne à l'autre. Une carte ouverte (fenêtre)
// a une description en haut, des checklists (une ou plusieurs), des commentaires signés et datés, une couleur.
// Le tableau entier est enregistré après chaque changement (version vérifiée).

import { el } from "./dom.js";
import { notify } from "./notify.js";
import { confirmDialog } from "./confirm.js";
import { renderBlocks } from "./render.js";
import { saveQueue } from "./save-queue.js";
import { mergeBoard } from "./merge-board.js";
import * as boardModel from "./kanban-board.js";

const COLORS = [
  ["rouge", "Rouge"],
  ["orange", "Orange"],
  ["jaune", "Jaune"],
  ["vert", "Vert"],
  ["cyan", "Cyan"],
  ["violet", "Violet"],
];

export async function attachKanban({ container, workspace, pageId, api, login }) {
  const url = `/workspaces/${encodeURIComponent(workspace)}/kanban/${pageId.split("/").map(encodeURIComponent).join("/")}`;
  const loaded = await api(url);
  let columns = loaded.columns;
  let version = loaded.version;
  let addingCardTo = null; // colonne où l'on saisit une nouvelle carte
  let addingColumn = false;
  let opened = null; // [colonne, carte] de la carte ouverte
  let dragging = null; // { kind: "card", column, index } ou { kind: "column", index }

  const board = el("div", { class: "kanban", role: "region", "aria-label": "Tableau Kanban" });
  const dialog = el("dialog", { class: "kanban-dialog", "aria-label": "Carte" });
  container.replaceChildren(board, dialog);

  // --- Enregistrement : un à la fois, dans l'ordre ; relu ensuite si l'affichage dépend du serveur ---

  const plain = (of = columns) => JSON.parse(JSON.stringify(of, (key, value) => (key.endsWith("_blocks") ? undefined : value)));
  let base = plain(); // le tableau tel que le serveur l'a, d'après le dernier enregistrement ou la dernière lecture
  // Une coupure : on le dit ; les changements restent à l'écran et partent avec le prochain enregistrement.
  const queue = saveQueue((error) => notify(`${error.message} Le tableau sera enregistré au prochain changement.`, "error"));
  let latest = null; // le dernier tableau donné à enregistrer
  function save({ reload = false } = {}) {
    const snapshot = plain();
    latest = snapshot;
    queue(async () => {
      try {
        version = (await api(url, { method: "PUT", body: { version, columns: snapshot } })).version;
        base = snapshot;
        if (reload) {
          const fresh = await api(url);
          // Changé pendant la relecture : le tableau relu est déjà dépassé, il n'est pas pris.
          if (latest === snapshot) adopt(fresh);
        }
      } catch (error) {
        // Pas de réponse (coupure) : le tableau reste tel quel à l'écran, et part avec le prochain enregistrement.
        if (!error.status) throw error;
        if (error.status === 409 && (await saveMerged(snapshot))) return;
        notify(`${error.message} Le tableau est rechargé.`, "error");
        adopt(await api(url));
      }
    });
    render();
  }

  // Changé ailleurs entre-temps : nos changements et les siens sont fusionnés, s'ils ne touchent pas la même colonne.
  async function saveMerged(snapshot) {
    const fresh = await api(url);
    const merged = mergeBoard(base, snapshot, plain(fresh.columns));
    if (!merged) return false;
    await api(url, { method: "PUT", body: { version: fresh.version, columns: merged } });
    notify("Le tableau avait changé ailleurs : vos changements sont ajoutés aux siens.");
    adopt(await api(url));
    return true;
  }

  function adopt(fresh) {
    columns = fresh.columns;
    version = fresh.version;
    base = plain();
    if (opened && !columns[opened[0]]?.cards[opened[1]]) closeCard();
    render();
  }

  // Changé ailleurs : relu, sauf pendant une saisie ou avec une carte ouverte (relu à la fermeture).
  let changedMeanwhile = false;
  function refresh() {
    if (opened || addingCardTo !== null || addingColumn || board.querySelector("input:focus, textarea:focus")) {
      changedMeanwhile = true;
      return;
    }
    queue(async () => {
      const asked = latest;
      const fresh = await api(url);
      // Changé ici pendant la relecture : l'enregistrement qui suit fusionnera les deux versions.
      if (fresh.version !== version && latest === asked) adopt(fresh);
    });
  }

  // --- Le tableau ---

  function render() {
    board.replaceChildren(
      ...columns.map((column, i) => renderColumn(column, i)),
      addingColumn
        ? inlineInput({ label: "Titre de la colonne", onEnter: addColumn, onClose: () => ((addingColumn = false), render()), keepOpen: false })
        : el("button", { type: "button", class: "kanban-add-column", "aria-label": "Ajouter une colonne", onclick: () => ((addingColumn = true), render()) }, ["+ Ajouter une colonne"]),
    );
    board.querySelector(".kanban-inline")?.focus();
    if (opened) renderCard();
  }

  function renderColumn(column, i) {
    const title = el("h2", { class: "kanban-column-title", tabindex: "0", title: "Cliquer pour renommer" }, [column.title]);
    title.addEventListener("click", () => renameColumn(i, title));
    const header = el("div", { class: "kanban-column-header", draggable: "true" }, [
      title,
      el("span", { class: "kanban-count" }, [String(column.cards.length)]),
      el("button", { type: "button", class: "kanban-icon-button", "aria-label": "Supprimer la colonne", title: "Supprimer la colonne", onclick: () => deleteColumn(i) }, ["×"]),
    ]);
    header.addEventListener("dragstart", (event) => {
      dragging = { kind: "column", index: i };
      event.dataTransfer.setData("text/plain", column.title);
      event.dataTransfer.effectAllowed = "move";
    });
    const cards = el("div", { class: "kanban-cards" }, column.cards.map((card, j) => renderCardTile(card, i, j)));
    cards.addEventListener("dragover", (event) => {
      if (dragging?.kind !== "card") return;
      event.preventDefault();
      event.stopPropagation();
    });
    cards.addEventListener("drop", (event) => {
      if (dragging?.kind !== "card") return;
      event.preventDefault();
      event.stopPropagation();
      moveCard(dragging, i, insertionIndex(cards, ".kanban-card", event.clientY, "y"));
    });
    const section = el("section", { class: "kanban-column", "data-index": i }, [
      header,
      cards,
      addingCardTo === i
        ? inlineInput({ label: "Titre de la carte", onEnter: (text) => addCard(i, text), onClose: () => ((addingCardTo = null), render()), keepOpen: true })
        : el("button", { type: "button", class: "kanban-add-card", "aria-label": "Ajouter une carte", onclick: () => ((addingCardTo = i), render()) }, ["+ Ajouter une carte"]),
    ]);
    section.addEventListener("dragover", (event) => {
      if (dragging?.kind === "column") event.preventDefault();
    });
    section.addEventListener("drop", (event) => {
      if (dragging?.kind !== "column") return;
      event.preventDefault();
      moveColumn(dragging.index, insertionIndex(board, ".kanban-column", event.clientX, "x"));
    });
    return section;
  }

  function renderCardTile(card, i, j) {
    const done = card.checklists.reduce((n, k) => n + k.items.filter((item) => item.done).length, 0);
    const total = card.checklists.reduce((n, k) => n + k.items.length, 0);
    const badges = [
      card.description ? el("span", { class: "kanban-badge kanban-badge-description", title: "Cette carte a une description" }, ["≡"]) : null,
      total ? el("span", { class: `kanban-badge kanban-badge-checklist${done === total ? " complete" : ""}`, title: "Checklists" }, [`${done}/${total}`]) : null,
      card.comments.length ? el("span", { class: "kanban-badge kanban-badge-comments", title: "Commentaires" }, [String(card.comments.length)]) : null,
    ].filter(Boolean);
    const tile = el("article", { class: `kanban-card${card.color ? ` color-${card.color}` : ""}`, draggable: "true", tabindex: "0" }, [
      el("div", { class: "kanban-card-title" }, [card.title]),
      ...(badges.length ? [el("div", { class: "kanban-badges" }, badges)] : []),
    ]);
    tile.addEventListener("click", () => openCard(i, j));
    tile.addEventListener("keydown", (event) => event.key === "Enter" && openCard(i, j));
    tile.addEventListener("dragstart", (event) => {
      dragging = { kind: "card", column: i, index: j };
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

  // --- Colonnes ---

  function addColumn(title) {
    columns.push({ title, cards: [] });
    addingColumn = false;
    save();
  }

  function renameColumn(i, title) {
    const input = el("input", { class: "kanban-inline kanban-column-input", "aria-label": "Titre de la colonne", value: columns[i].title });
    let done = false;
    const finish = (keep) => {
      if (done) return;
      done = true;
      const text = input.value.trim();
      if (keep && text && text !== columns[i].title) {
        columns[i].title = text;
        save();
      } else render();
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

  async function deleteColumn(i) {
    const count = columns[i].cards.length;
    if (count) {
      const ok = await confirmDialog({
        title: "Supprimer cette colonne ?",
        message: `« ${columns[i].title} » sera supprimée, avec ${count} carte${count > 1 ? "s" : ""}.`,
        confirm: "Supprimer",
      });
      if (!ok) return;
    }
    columns.splice(i, 1);
    save();
  }

  function moveColumn(from, to) {
    dragging = null;
    boardModel.moveColumn(columns, from, to) ? save() : render();
  }

  // --- Cartes ---

  function addCard(i, title) {
    columns[i].cards.push({ title, description: "", checklists: [], comments: [], color: "" });
    save();
  }

  function moveCard(from, toColumn, toIndex) {
    dragging = null;
    boardModel.moveCard(columns, from, toColumn, toIndex) ? save() : render();
  }

  // --- La carte ouverte ---

  let editing = null; // ce qu'on modifie dans la carte : « description », ["item", k], ["checklist"], ["comment", c]…

  function openCard(i, j) {
    opened = [i, j];
    editing = null;
    renderCard();
    if (!dialog.open) dialog.showModal();
  }

  function closeCard() {
    opened = null;
    editing = null;
    if (dialog.open) dialog.close();
    if (changedMeanwhile) {
      changedMeanwhile = false;
      refresh();
    }
  }

  dialog.addEventListener("close", () => {
    if (opened) closeCard();
    render();
  });
  dialog.addEventListener("click", (event) => event.target === dialog && closeCard()); // clic sur le fond

  const card = () => columns[opened[0]].cards[opened[1]];

  function renderCard() {
    const c = card();
    const title = el("input", { class: "kanban-dialog-title", "aria-label": "Titre de la carte", value: c.title });
    const saveTitle = () => {
      const text = title.value.trim();
      if (text && text !== c.title) {
        c.title = text;
        save();
      }
    };
    title.addEventListener("keydown", (event) => event.key === "Enter" && (event.preventDefault(), saveTitle()));
    title.addEventListener("blur", saveTitle);
    dialog.replaceChildren(
      el("div", { class: "kanban-dialog-head" }, [
        title,
        el("button", { type: "button", class: "kanban-icon-button", "aria-label": "Fermer", onclick: closeCard }, ["×"]),
      ]),
      el("div", { class: "kanban-colors", role: "group", "aria-label": "Couleur" }, [
        ...COLORS.map(([color, label]) =>
          el("button", { type: "button", class: `kanban-color${c.color === color ? " chosen" : ""}`, "aria-label": label, title: label, onclick: () => setColor(color) }, [
            el("span", { class: `swatch color-${color}`, "aria-hidden": "true" }),
          ]),
        ),
        el("button", { type: "button", class: `kanban-color${c.color ? "" : " chosen"}`, "aria-label": "Sans couleur", title: "Sans couleur", onclick: () => setColor("") }, [
          el("span", { class: "swatch", "aria-hidden": "true" }),
        ]),
      ]),
      descriptionSection(c),
      checklistsSection(c),
      commentsSection(c),
      el("div", { class: "kanban-dialog-foot" }, [
        el("button", { type: "button", class: "button danger", "aria-label": "Supprimer la carte", onclick: deleteCard }, ["Supprimer la carte"]),
      ]),
    );
    dialog.querySelector(".kanban-focus")?.focus();
  }

  function setColor(color) {
    card().color = color;
    save();
  }

  async function deleteCard() {
    const ok = await confirmDialog({ title: "Supprimer cette carte ?", message: `« ${card().title} » sera supprimée.`, confirm: "Supprimer" });
    if (!ok) return;
    const [i, j] = opened;
    closeCard();
    columns[i].cards.splice(j, 1);
    save();
  }

  // Description (en haut) : affichée mise en forme ; « Modifier » ouvre son Markdown.
  function descriptionSection(c) {
    const heading = el("h3", { class: "kanban-section-title" }, ["Description"]);
    if (editing === "description") {
      const input = el("textarea", { class: "kanban-description-input kanban-focus", "aria-label": "Description", rows: 6 });
      input.value = c.description;
      return el("section", { class: "kanban-section" }, [
        heading,
        input,
        el("div", { class: "kanban-actions" }, [
          el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer la description", onclick: () => {
            c.description = input.value.trim();
            editing = null;
            save({ reload: true }); // relue : le serveur la donne mise en forme
          } }, ["Enregistrer"]),
          el("button", { type: "button", class: "button", onclick: () => ((editing = null), renderCard()) }, ["Annuler"]),
        ]),
      ]);
    }
    const shown = c.description_blocks?.length
      ? renderBlocks(c.description_blocks, { workspace })
      : c.description
        ? [el("p", {}, [c.description])]
        : [el("p", { class: "empty" }, ["Aucune description."])];
    return el("section", { class: "kanban-section" }, [
      el("div", { class: "kanban-section-head" }, [
        heading,
        el("button", { type: "button", class: "button", "aria-label": "Modifier la description", onclick: () => ((editing = "description"), renderCard()) }, ["Modifier"]),
      ]),
      el("div", { class: "kanban-description" }, shown),
    ]);
  }

  // Checklists : une ou plusieurs, chacune avec son avancement.
  function checklistsSection(c) {
    const list = c.checklists.map((checklist, k) => {
      const [done, total] = [checklist.items.filter((item) => item.done).length, checklist.items.length];
      const percent = total ? Math.round((100 * done) / total) : 0;
      const name = el("span", { class: "kanban-checklist-name", title: "Cliquer pour renommer" }, [checklist.name]);
      name.addEventListener("click", () => ((editing = ["checklist-name", k]), renderCard()));
      const items = checklist.items.map((item, n) =>
        el("div", { class: `kanban-item${item.done ? " done" : ""}` }, [
          el("label", {}, [
            el("input", { type: "checkbox", checked: item.done, onchange: (event) => ((item.done = event.target.checked), save()) }),
            item.text,
          ]),
          el("button", { type: "button", class: "kanban-icon-button", "aria-label": `Supprimer « ${item.text} »`, onclick: () => (checklist.items.splice(n, 1), save()) }, ["×"]),
        ]),
      );
      const adding = Array.isArray(editing) && editing[0] === "item" && editing[1] === k;
      return el("div", { class: "kanban-checklist" }, [
        el("div", { class: "kanban-checklist-head" }, [
          Array.isArray(editing) && editing[0] === "checklist-name" && editing[1] === k
            ? withFocus(inlineInput({ label: "Nom de la checklist", value: checklist.name, keepOpen: false,
                onEnter: (text) => ((checklist.name = text), (editing = null), save()),
                onClose: () => ((editing = null), renderCard()) }))
            : name,
          el("span", { class: "kanban-progress" }, [`${percent} %`]),
          el("button", { type: "button", class: "kanban-icon-button", "aria-label": `Supprimer la checklist « ${checklist.name} »`, onclick: () => (c.checklists.splice(k, 1), save()) }, ["×"]),
        ]),
        el("div", { class: "kanban-progress-bar" }, [el("span", { style: `width: ${percent}%` })]),
        ...items,
        adding
          ? withFocus(inlineInput({ label: "Nouvel élément", keepOpen: true,
              onEnter: (text) => (checklist.items.push({ text, done: false }), save()),
              onClose: () => ((editing = null), renderCard()) }))
          : el("button", { type: "button", class: "kanban-add-item", "aria-label": "Ajouter un élément", onclick: () => ((editing = ["item", k]), renderCard()) }, ["+ Ajouter un élément"]),
      ]);
    });
    const addingChecklist = Array.isArray(editing) && editing[0] === "checklist";
    return el("section", { class: "kanban-section" }, [
      el("h3", { class: "kanban-section-title" }, ["Checklists"]),
      ...list,
      addingChecklist
        ? withFocus(inlineInput({ label: "Nom de la checklist", keepOpen: false,
            onEnter: (text) => (c.checklists.push({ name: text, items: [] }), (editing = null), save()),
            onClose: () => ((editing = null), renderCard()) }))
        : el("button", { type: "button", class: "button", "aria-label": "Ajouter une checklist", onclick: () => ((editing = ["checklist"]), renderCard()) }, ["+ Ajouter une checklist"]),
    ]);
  }

  // Commentaires : du plus récent au plus ancien ; on modifie ou supprime les siens.
  function commentsSection(c) {
    const input = el("textarea", { class: "kanban-comment-input", "aria-label": "Écrire un commentaire", placeholder: "Écrire un commentaire…", rows: 2 });
    const comments = c.comments.map((comment, n) => ({ comment, n })).reverse().map(({ comment, n }) => {
      const mine = comment.author === login;
      if (Array.isArray(editing) && editing[0] === "comment" && editing[1] === n) {
        const text = el("textarea", { class: "kanban-focus", "aria-label": "Commentaire", rows: 3 });
        text.value = comment.text;
        return el("div", { class: "kanban-comment" }, [
          text,
          el("div", { class: "kanban-actions" }, [
            el("button", { type: "button", class: "button primary", "aria-label": "Enregistrer le commentaire", onclick: () => {
              if (!text.value.trim()) return;
              comment.text = text.value.trim();
              editing = null;
              save();
            } }, ["Enregistrer"]),
            el("button", { type: "button", class: "button", onclick: () => ((editing = null), renderCard()) }, ["Annuler"]),
          ]),
        ]);
      }
      return el("div", { class: "kanban-comment" }, [
        el("div", { class: "kanban-comment-meta" }, [
          el("span", { class: "kanban-comment-author" }, [comment.author]),
          el("span", { class: "kanban-comment-date" }, [comment.date]),
          ...(mine
            ? [
                el("button", { type: "button", class: "kanban-link-button", "aria-label": "Modifier le commentaire", onclick: () => ((editing = ["comment", n]), renderCard()) }, ["Modifier"]),
                el("button", { type: "button", class: "kanban-link-button", "aria-label": "Supprimer le commentaire", onclick: () => (c.comments.splice(n, 1), save()) }, ["Supprimer"]),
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
        el("button", { type: "button", class: "button primary", "aria-label": "Commenter", onclick: () => {
          if (!input.value.trim()) return;
          c.comments.push({ author: login, date: now(), text: input.value.trim() });
          save({ reload: true }); // relu : le wiki signe et date le commentaire
        } }, ["Commenter"]),
      ]),
      ...comments,
    ]);
  }

  function withFocus(input) {
    input.classList.add("kanban-focus");
    return input;
  }

  render();
  return { refresh };
}

function now() {
  const d = new Date();
  const two = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}`;
}

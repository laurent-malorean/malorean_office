// Édition bloc par bloc, comme dans Notion.
// Chaque bloc de premier niveau porte sa position (data-block) ; son Markdown est dans page.sources.

import { el, pageHref } from "./dom.js";
import { notify } from "./notify.js";

const LIST_MARKER = /^(\s*)([-*+] \[[ xX]\] |[-*+] |\d+[.)] )/;
const ONLY_MARKER = /^\s*([-*+] \[[ xX]\]|[-*+]|\d+[.)])\s*$/;
const PAGE_COMMAND = /^\/page\s+(.+)$/s;

let openEditor = null; // { dirty() }
let currentInstance = null;
let openMenu = null;

// Un seul écouteur pour toute la page : un clic ailleurs ferme le menu du bloc.
document.addEventListener("click", (event) => {
  if (openMenu && !openMenu.contains(event.target)) openMenu.hidden = true;
});

export function hasUnsavedBlock() {
  return openEditor?.dirty() ?? false;
}

/**
 * Rend les blocs modifiables.
 * onChange(page) : appelé avec la page renvoyée par le serveur après chaque modification.
 */
export function attachBlockEditor({ container, page, workspace, api, onChange }) {
  openEditor = null;
  const end = el("div", { class: "blocks-end", title: "Ajouter un bloc" }, [page.sources.length ? "" : "Cliquez ici pour écrire…"]);
  const path = `/workspaces/${encodeURIComponent(workspace)}/blocks/${page.id.split("/").map(encodeURIComponent).join("/")}`;

  async function send(action) {
    try {
      const updated = await api(path, { method: "POST", body: { ...action, version: page.version } });
      openEditor = null;
      onChange(updated);
      return updated;
    } catch (error) {
      notify(error.message, "error");
      if (error.status === 409) {
        openEditor = null;
        onChange(await api(`/workspaces/${encodeURIComponent(workspace)}/pages/${page.id.split("/").map(encodeURIComponent).join("/")}`));
      }
      return null;
    }
  }

  // --- Nouvelle page enfant : son lien apparaît à l'endroit où on la crée, puis on l'ouvre ---

  async function createPage(position, title) {
    try {
      const child = await api(`/workspaces/${encodeURIComponent(workspace)}/children/${page.id.split("/").map(encodeURIComponent).join("/")}`, {
        method: "POST",
        body: { title, position, version: page.version },
      });
      openEditor = null;
      notify(`Page « ${child.title} » créée.`);
      location.hash = pageHref(workspace, child.id);
      return true;
    } catch (error) {
      notify(error.message, "error");
      return false;
    }
  }

  function askPageTitle(position) {
    const input = el("input", { class: "page-create-input", type: "text", placeholder: "Titre de la nouvelle page", "aria-label": "Titre de la nouvelle page" });
    const row = el("div", { class: "block-editing page-create" }, [el("span", { "aria-hidden": "true" }, ["📄"]), input]);
    insertEditorAt(position, row);
    let done = false;
    openEditor = { dirty: () => !done && input.value.trim() !== "" };
    const close = () => {
      done = true;
      openEditor = null;
      onChange(page);
    };
    input.addEventListener("keydown", async (event) => {
      if (event.key === "Escape") close();
      if (event.key === "Enter" && input.value.trim()) {
        event.preventDefault();
        done = true;
        if (!(await createPage(position, input.value))) close();
      }
    });
    input.addEventListener("blur", () => setTimeout(() => !done && close(), 0));
    input.focus();
  }

  // --- Éditeur d'un bloc : une zone de texte à la place du bloc ---

  function edit(position, { insert = false, initial = null } = {}) {
    const original = insert ? "" : page.sources[position];
    const target = insert ? null : blockElement(position);
    const textarea = el("textarea", { class: "block-textarea", rows: "1", spellcheck: "true", "aria-label": "Markdown du bloc" });
    textarea.value = initial ?? original;
    const isListItem = target?.tagName === "LI" || (insert && LIST_MARKER.test(textarea.value));
    const wrapper = el(isListItem && target ? "li" : "div", { class: "block-editing" }, [textarea]);

    if (target) target.replaceWith(wrapper);
    else insertEditorAt(position, wrapper);

    let finished = false;
    const editor = { dirty: () => !finished && textarea.value !== original };
    openEditor = editor;

    const resize = () => {
      textarea.style.height = "auto";
      textarea.style.height = `${textarea.scrollHeight}px`;
    };

    const finish = async ({ save, thenNew = false }) => {
      if (finished) return;
      finished = true;
      const value = textarea.value;
      let next = position + 1;
      if (save && value !== original) {
        const updated = insert
          ? value.trim()
            ? await send({ action: "insert", position, markdown: value })
            : (cancel(), null)
          : await send({ action: "replace", position, markdown: value });
        if (!updated) return;
        // Un bloc peut devenir plusieurs blocs (ou disparaître) : on repart après ceux qu'il a produits.
        next = position + Math.max(0, updated.sources.length - page.sources.length + (insert ? 0 : 1));
        page = updated;
      } else {
        cancel();
        if (insert && !value.trim()) return;
      }
      if (thenNew) {
        const marker = value.match(LIST_MARKER);
        const prefill = marker && !ONLY_MARKER.test(value) ? marker[0].replace(/\[[xX]\]/, "[ ]").replace(/\d+/, "1") : "";
        reattach().edit(next, { insert: true, initial: prefill });
      }
    };

    // Annuler : on remet l'affichage tel qu'il était.
    const cancel = () => {
      openEditor = null;
      onChange(page);
    };

    textarea.addEventListener("input", resize);
    textarea.addEventListener("keydown", async (event) => {
      const code = textarea.value.startsWith("```") || textarea.value.startsWith("    ");
      if (event.key === "Escape") {
        event.preventDefault();
        finished = true;
        cancel();
      } else if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        finish({ save: true });
      } else if (event.key === "Enter" && !event.shiftKey && !code) {
        event.preventDefault();
        const command = insert && textarea.value.trim().match(PAGE_COMMAND);
        if (command) {
          // « /page Titre » : crée une page enfant à cet endroit.
          finished = true;
          if (!(await createPage(position, command[1]))) cancel();
          return;
        }
        if (ONLY_MARKER.test(textarea.value)) {
          // Entrée sur un élément de liste vide : on sort de la liste.
          textarea.value = "";
          resize();
          return;
        }
        finish({ save: true, thenNew: true });
      } else if (event.key === "Backspace" && textarea.value === "") {
        event.preventDefault();
        if (insert) {
          finished = true;
          cancel();
        } else {
          finish({ save: true });
        }
      }
    });
    textarea.addEventListener("blur", () => setTimeout(() => finish({ save: true }), 0));

    resize();
    textarea.focus();
    textarea.setSelectionRange(textarea.value.length, textarea.value.length);
  }

  function blockElement(position) {
    return container.querySelector(`:scope > [data-block="${position}"], :scope > .block-list > [data-block="${position}"]`);
  }

  // Place un éditeur de nouveau bloc avant le bloc à cette position (ou à la fin).
  function insertEditorAt(position, wrapper) {
    const before = blockElement(position);
    if (!before) {
      end.before(wrapper);
    } else if (before.tagName === "LI") {
      if (wrapper.tagName === "LI") before.before(wrapper);
      else splitListBefore(before).before(wrapper);
    } else {
      before.before(wrapper);
    }
  }

  // Coupe une liste avant cet élément pour y glisser un bloc qui n'est pas un élément de liste.
  function splitListBefore(item) {
    const list = item.parentElement;
    if (item === list.firstElementChild) return list;
    const rest = el(list.tagName.toLowerCase(), { class: list.className });
    let node = item;
    while (node) {
      const next = node.nextElementSibling;
      rest.append(node);
      node = next;
    }
    list.after(rest);
    return rest;
  }

  // --- Poignée au survol : ajouter, déplacer, supprimer ---

  const handle = el("div", { class: "block-handle", hidden: true }, [
    el("button", { type: "button", class: "handle-button", title: "Ajouter un bloc en dessous", "aria-label": "Ajouter un bloc en dessous" }, ["+"]),
    el("button", { type: "button", class: "handle-button", title: "Actions du bloc", "aria-label": "Actions du bloc" }, ["⋮⋮"]),
  ]);
  const [addButton, menuButton] = handle.children;
  const menu = el("div", { class: "block-menu", role: "menu", hidden: true });
  container.append(handle, menu);
  let hovered = null;

  container.addEventListener("mousemove", (event) => {
    if (openEditor || !menu.hidden) return;
    const block = event.target.closest("[data-block]");
    if (!block || !container.contains(block)) return;
    hovered = Number(block.dataset.block);
    const box = block.getBoundingClientRect();
    const origin = container.getBoundingClientRect();
    handle.style.top = `${box.top - origin.top}px`;
    handle.hidden = false;
  });
  container.addEventListener("mouseleave", () => menu.hidden && (handle.hidden = true));

  addButton.addEventListener("click", () => {
    handle.hidden = true;
    edit(hovered + 1, { insert: true });
  });

  menuButton.addEventListener("click", (event) => {
    event.stopPropagation();
    const position = hovered;
    const last = page.sources.length - 1;
    const item = (label, action, disabled = false) =>
      el("button", { type: "button", role: "menuitem", class: "block-menu-item", disabled, onclick: () => ((menu.hidden = true), (handle.hidden = true), action()) }, [label]);
    menu.replaceChildren(
      item("Modifier", () => edit(position)),
      item("Insérer au-dessus", () => edit(position, { insert: true })),
      item("Nouvelle page en dessous", () => askPageTitle(position + 1)),
      item("Monter", () => send({ action: "move", position, offset: -1 }), position === 0),
      item("Descendre", () => send({ action: "move", position, offset: 1 }), position === last),
      el("div", { class: "block-menu-sep" }),
      item("Supprimer", () => send({ action: "delete", position })),
    );
    menu.style.top = handle.style.top;
    menu.hidden = false;
    openMenu = menu;
  });

  // --- Clic sur un bloc : on le modifie ---

  container.addEventListener("click", (event) => {
    if (openEditor || event.target.closest("a, button, input, .block-handle, .block-menu, .block-editing")) return;
    if (window.getSelection()?.toString()) return; // une sélection de texte n'ouvre pas l'éditeur
    const block = event.target.closest("[data-block]");
    if (block && container.contains(block)) edit(Number(block.dataset.block));
  });

  // --- Cases à cocher : un clic coche ou décoche ---

  container.querySelectorAll(":scope > [data-block] input[type=checkbox], :scope > .block-list > [data-block] input[type=checkbox]").forEach((box) => {
    box.disabled = false;
    box.addEventListener("change", () => {
      const position = Number(box.closest("[data-block]").dataset.block);
      const markdown = page.sources[position].replace(/^(\s*[-*+] )\[[ xX]\]/, (_, start) => `${start}[${box.checked ? "x" : " "}]`);
      send({ action: "replace", position, markdown });
    });
  });

  // --- Fin de page : cliquer sous le dernier bloc ajoute un bloc ---

  end.addEventListener("click", () => !openEditor && edit(page.sources.length, { insert: true }));
  container.append(end);

  // Après une modification, la page est redessinée : l'éditeur suivant s'ouvre sur le nouvel affichage.
  function reattach() {
    return { edit: (position, options) => window.requestAnimationFrame(() => currentInstance?.edit(position, options)) };
  }

  const instance = { edit, askPageTitle };
  currentInstance = instance;
  return instance;
}

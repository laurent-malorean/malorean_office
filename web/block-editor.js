// Édition bloc par bloc, comme dans Notion.
// Chaque bloc de premier niveau porte sa position (data-block) ; son Markdown est dans page.sources.

import { rebaseEdit } from "./rebase-edit.js";
import { el, pageHref } from "./dom.js";
import { notify } from "./notify.js";
import { currentLine, indent, indentAll, isListLine, makeLink, markerWidth, outdent, toggleWrap } from "./text-editing.js";

const LIST_MARKER = /^(\s*)([-*+] \[[ xX]\] |[-*+] |\d+[.)] )/;
const ONLY_MARKER = /^\s*([-*+] \[[ xX]\]|[-*+]|\d+[.)])\s*$/;
const PAGE_COMMAND = /^\/page\s+(.+)$/s;
// Une ligne vide est un bloc qui ne contient qu'un espace insécable (le Markdown ignore les lignes blanches).
const EMPTY_LINE = "&nbsp;";
const SLASH = /^\/([^\n]*)$/;

// Menu « / » : ce qu'on peut insérer au début d'un bloc, comme dans Notion.
// template : Markdown mis dans le bloc ; caret : position du curseur (fin par défaut).
const SLASH_COMMANDS = [
  { icon: "¶", label: "Texte", keys: "paragraphe", template: "" },
  { icon: "📄", label: "Page", keys: "sous-page enfant nouvelle", page: "page" },
  { icon: "🧠", label: "MindMapping", keys: "carte mentale mind map mindmap", page: "mindmap" },
  { icon: "▦", label: "Kanban", keys: "tableau trello taches colonnes cartes", page: "kanban" },
  { icon: "📎", label: "Pièce jointe", keys: "fichier image document attachment upload", attach: true },
  { icon: "📑", label: "PDF depuis une adresse", keys: "pdf import adresse url source lien", importPdf: true },
  { icon: "H1", label: "Titre 1", keys: "heading h1", template: "# " },
  { icon: "H2", label: "Titre 2", keys: "heading h2", template: "## " },
  { icon: "H3", label: "Titre 3", keys: "heading h3", template: "### " },
  { icon: "•", label: "Puce", keys: "liste bullet", template: "- " },
  { icon: "1.", label: "Liste numérotée", keys: "numero ordonnee", template: "1. " },
  { icon: "☑", label: "Case à cocher", keys: "tache todo", template: "- [ ] " },
  { icon: "❝", label: "Citation", keys: "quote", template: "> " },
  { icon: "</>", label: "Bloc de code", keys: "code", template: "```\n\n```", caret: 4 },
  { icon: "—", label: "Séparateur", keys: "ligne divider hr", template: "---", immediate: true },
  // Un choix par type de callout (couleur et icône d'Obsidian).
  ...[
    ["note", "Note", "✎"],
    ["tip", "Astuce", "✦"],
    ["info", "Info", "ℹ"],
    ["success", "Succès", "✓"],
    ["question", "Question", "?"],
    ["warning", "Avertissement", "⚠"],
    ["danger", "Danger", "⚡"],
    ["failure", "Échec", "✕"],
    ["bug", "Bug", "🐞"],
    ["example", "Exemple", "☷"],
    ["quote", "Citation", "❝"],
    ["abstract", "Résumé", "☰"],
    ["todo", "À faire", "☑"],
  ].map(([kind, label, icon]) => ({ icon, label: `Callout ${label}`, keys: `encadre ${kind}`, template: `> [!${kind}]\n> ` })),
];

// « [[ » ou « @ » (en début de mot) suivis du début d'un titre : choisir une page à lier.
const LINK_TRIGGER = /(\[\[|(?<=^|\s)@)([^[\]\n@]{0,40})$/;

function simplify(text) {
  return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function matchingCommands(query) {
  const words = simplify(query).split(/\s+/).filter(Boolean);
  return SLASH_COMMANDS.filter((c) => words.every((w) => simplify(`${c.label} ${c.keys}`).includes(w)));
}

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
export function attachBlockEditor({ container, page, workspace, api, onChange, findPages = async () => [] }) {
  openEditor = null;
  const end = el("div", { class: "blocks-end", title: "Ajouter un bloc" }, [page.sources.length ? "" : "Cliquez ici pour écrire, ou tapez « / » pour insérer un bloc ou une page…"]);
  const path = `/workspaces/${encodeURIComponent(workspace)}/blocks/${page.id.split("/").map(encodeURIComponent).join("/")}`;

  async function send(action) {
    try {
      const updated = await api(path, { method: "POST", body: { ...action, version: page.version } });
      openEditor = null;
      onChange(updated);
      return updated;
    } catch (error) {
      if (error.status === 409) return sendAgain(action);
      notify(error.message, "error");
      return null;
    }
  }

  // La page a changé ailleurs (une IA, Obsidian, un autre onglet) : l'opération est refaite sur la nouvelle version,
  // rien de ce qui a été saisi n'est perdu.
  async function sendAgain(action) {
    openEditor = null;
    try {
      const fresh = await api(`/workspaces/${encodeURIComponent(workspace)}/pages/${page.id.split("/").map(encodeURIComponent).join("/")}`);
      const rebased = rebaseEdit(action, page.sources, fresh.sources);
      if (!rebased) {
        notify("La page a changé ailleurs : ce bloc n'y est plus tel quel, rien n'a été fait.", "error");
        onChange(fresh);
        return null;
      }
      const updated = await api(path, { method: "POST", body: { ...rebased.edit, version: fresh.version } });
      notify(rebased.kept
        ? "Ce bloc avait changé ailleurs : votre texte est gardé juste avant lui."
        : "La page avait changé ailleurs : votre modification est faite sur sa nouvelle version.");
      onChange(updated);
      return updated;
    } catch (error) {
      notify(error.message, "error");
      return null;
    }
  }

  // --- Nouvelle page enfant (page, ou carte mentale) : son lien apparaît à l'endroit où on la crée, puis on l'ouvre ---

  const NEW_PAGE = {
    page: { route: "children", icon: "📄", label: "Titre de la nouvelle page", created: "Page" },
    mindmap: { route: "mindmaps", icon: "🧠", label: "Nom de la carte mentale", created: "Carte mentale" },
    kanban: { route: "kanbans", icon: "▦", label: "Nom du tableau", created: "Tableau" },
  };

  async function createPage(position, title, kind = "page") {
    try {
      const child = await api(`/workspaces/${encodeURIComponent(workspace)}/${NEW_PAGE[kind].route}/${page.id.split("/").map(encodeURIComponent).join("/")}`, {
        method: "POST",
        body: { title, position, version: page.version },
      });
      openEditor = null;
      notify(`${NEW_PAGE[kind].created} « ${child.title} » créée.`);
      location.hash = pageHref(workspace, child.id);
      return true;
    } catch (error) {
      notify(error.message, "error");
      return false;
    }
  }

  // --- Pièce jointe : le fichier choisi est envoyé, et son bloc apparaît à cet endroit ---

  async function uploadFile(position, file, version = page.version) {
    const pageId = page.id.split("/").map(encodeURIComponent).join("/");
    const query = new URLSearchParams({ name: file.name, position, version });
    notify(`Envoi de « ${file.name} »…`);
    try {
      const response = await fetch(`/api/workspaces/${encodeURIComponent(workspace)}/attachments/${pageId}?${query}`, { method: "POST", body: file });
      if (!response.ok) {
        const detail = await response.json().catch(() => null);
        throw new Error(typeof detail?.detail === "string" ? detail.detail : response.statusText);
      }
      notify(`« ${file.name} » est joint à la page.`);
    } catch (error) {
      notify(error.message, "error");
    }
    openEditor = null;
    onChange(await api(`/workspaces/${encodeURIComponent(workspace)}/pages/${pageId}`));
  }

  // Ouvre le sélecteur de fichiers (dans le geste de l'utilisateur : sinon le navigateur le bloque).
  // replacing : le bloc en cours (« /pièce… ») est d'abord retiré.
  function pickFile(position, { replacing = false } = {}) {
    const input = el("input", { type: "file", hidden: true });
    document.body.append(input);
    const done = () => input.remove();
    input.addEventListener("cancel", () => (done(), (openEditor = null), onChange(page)));
    input.addEventListener("change", async () => {
      const file = input.files[0];
      done();
      if (!file) return;
      let version = page.version;
      if (replacing) {
        const updated = await send({ action: "delete", position });
        if (!updated) return;
        version = updated.version;
      }
      await uploadFile(position, file, version);
    });
    input.click();
  }

  // --- « /pdf » : une page « source, Raw, Transcript » créée depuis l'adresse d'un PDF ---

  function askPdfImport(position) {
    const url = el("input", { class: "page-create-input", type: "url", placeholder: "Adresse du PDF (https://…)", "aria-label": "Adresse du PDF" });
    const title = el("input", { class: "page-create-input", type: "text", placeholder: "Titre de la nouvelle page", "aria-label": "Titre de la nouvelle page" });
    const row = el("div", { class: "block-editing page-create pdf-import" }, [el("span", { "aria-hidden": "true" }, ["📑"]), url, title]);
    insertEditorAt(position, row);
    let done = false;
    openEditor = { dirty: () => !done && (url.value.trim() !== "" || title.value.trim() !== "") };
    const close = () => {
      done = true;
      openEditor = null;
      onChange(page);
    };
    const submit = async () => {
      done = true;
      notify("Téléchargement du PDF…");
      try {
        const child = await api(`/workspaces/${encodeURIComponent(workspace)}/imports/${page.id.split("/").map(encodeURIComponent).join("/")}`, {
          method: "POST",
          body: { url: url.value.trim(), title: title.value.trim(), position, version: page.version },
        });
        openEditor = null;
        notify(`Page « ${child.title} » créée ; la transcription arrive dans un instant.`);
        location.hash = pageHref(workspace, child.id);
      } catch (error) {
        done = false;
        notify(error.message, "error");
      }
    };
    for (const input of [url, title]) {
      input.addEventListener("keydown", (event) => {
        if (event.key === "Escape") close();
        if (event.key !== "Enter") return;
        event.preventDefault();
        if (!url.value.trim()) return url.focus();
        if (!title.value.trim()) return title.focus();
        submit();
      });
    }
    row.addEventListener("focusout", () => setTimeout(() => !done && !row.contains(document.activeElement) && close(), 0));
    url.focus();
  }

  function askPageTitle(position, kind = "page") {
    const { icon, label } = NEW_PAGE[kind];
    const input = el("input", { class: "page-create-input", type: "text", placeholder: label, "aria-label": label });
    const row = el("div", { class: "block-editing page-create" }, [el("span", { "aria-hidden": "true" }, [icon]), input]);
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
        if (!(await createPage(position, input.value, kind))) close();
      }
    });
    input.addEventListener("blur", () => setTimeout(() => !done && close(), 0));
    input.focus();
  }

  // --- Éditeur d'un bloc : une zone de texte à la place du bloc ---

  function edit(position, { insert = false, initial = null } = {}) {
    const original = insert ? "" : page.sources[position];
    const shown = original === EMPTY_LINE ? "" : original; // une ligne vide s'ouvre vide
    const target = insert ? null : blockElement(position);
    const textarea = el("textarea", {
      class: "block-textarea",
      rows: "1",
      spellcheck: "true",
      placeholder: "Écrivez, ou tapez « / » pour insérer un bloc ou une page",
      "aria-label": "Markdown du bloc",
    });
    textarea.value = initial ?? shown;
    const isListItem = target?.tagName === "LI" || (insert && LIST_MARKER.test(textarea.value));
    const wrapper = el(isListItem && target ? "li" : "div", { class: "block-editing" }, [textarea]);

    if (target) target.replaceWith(wrapper);
    else insertEditorAt(position, wrapper);

    let finished = false;
    const editor = { dirty: () => !finished && textarea.value !== shown };
    openEditor = editor;

    const resize = () => {
      textarea.style.height = "auto";
      textarea.style.height = `${textarea.scrollHeight}px`;
    };

    const finish = async ({ save, thenNew = false }) => {
      if (finished) return;
      finished = true;
      // Un « / » seul (menu ouvert puis abandonné) ne crée pas de bloc.
      const value = textarea.value.trim() === "/" ? "" : textarea.value;
      let next = position + 1;
      const changed = value !== shown && value !== original;
      if (save && changed && !(insert && !value.trim())) {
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

    // --- Menu « / » ---

    const slashMenu = el("div", { class: "slash-menu", role: "listbox", "aria-label": "Insérer", hidden: true });
    wrapper.append(slashMenu);
    let choices = [];
    let selected = 0;

    const updateSlashMenu = () => {
      const query = textarea.value.match(SLASH);
      choices = query ? matchingCommands(query[1]) : [];
      slashMenu.hidden = choices.length === 0;
      selected = Math.min(selected, Math.max(0, choices.length - 1));
      slashMenu.replaceChildren(
        ...choices.map((command, i) =>
          el(
            "div",
            {
              class: `slash-item${i === selected ? " selected" : ""}`,
              role: "option",
              "aria-selected": String(i === selected),
              onmousedown: (event) => (event.preventDefault(), applyCommand(command)),
            },
            [el("span", { class: "slash-icon", "aria-hidden": "true" }, [command.icon]), command.label],
          ),
        ),
      );
      slashMenu.children[selected]?.scrollIntoView({ block: "nearest" });
    };

    const applyCommand = async (command) => {
      slashMenu.hidden = true;
      if (command.importPdf) {
        finished = true;
        openEditor = null;
        if (insert) {
          wrapper.remove();
          askPdfImport(position);
        } else if (await send({ action: "delete", position })) {
          reattach().askPdfImport(position);
        }
        return;
      }
      if (command.attach) {
        finished = true;
        pickFile(position, { replacing: !insert });
        return;
      }
      if (command.page) {
        // La page se crée à l'endroit de ce bloc ; un bloc existant (vide) est retiré.
        finished = true;
        openEditor = null;
        if (insert) {
          wrapper.remove();
          askPageTitle(position, command.page);
        } else if (await send({ action: "delete", position })) {
          reattach().askPageTitle(position, command.page);
        }
        return;
      }
      textarea.value = command.template;
      const caret = command.caret ?? command.template.length;
      textarea.setSelectionRange(caret, caret);
      resize();
      if (command.immediate) finish({ save: true, thenNew: true });
    };

    // --- Lien vers une page existante : « [[ » ou « @ » ---

    const picker = el("div", { class: "link-picker", role: "listbox", "aria-label": "Lier une page", hidden: true });
    wrapper.append(picker);
    let found = [];
    let chosen = 0;
    let trigger = null; // { start, end } : texte « [[requête » à remplacer

    let asked = 0; // seule la réponse à la dernière saisie est affichée
    const updatePicker = async () => {
      const caret = textarea.selectionStart;
      const match = textarea.value.slice(0, caret).match(LINK_TRIGGER);
      const ask = ++asked;
      if (match?.[0] !== trigger?.text) {
        // Nouvelle saisie : l'ancienne liste disparaît, Entrée ne peut pas y choisir une page.
        found = [];
        picker.hidden = true;
      }
      let pages = [];
      if (match) {
        try {
          pages = await findPages(match[2]);
        } catch {
          pages = []; // connexion perdue… : pas de liste, la saisie continue
        }
      }
      if (ask !== asked) return;
      found = pages.filter((p) => p.id !== page.id).slice(0, 8);
      trigger = match ? { start: caret - match[0].length, end: caret, text: match[0] } : null;
      picker.hidden = found.length === 0;
      chosen = Math.min(chosen, Math.max(0, found.length - 1));
      picker.replaceChildren(
        ...found.map((p, i) =>
          el(
            "div",
            {
              class: `slash-item${i === chosen ? " selected" : ""}`,
              role: "option",
              "aria-selected": String(i === chosen),
              onmousedown: (event) => (event.preventDefault(), choosePage(p)),
            },
            [
              el("span", { class: "slash-icon", "aria-hidden": "true" }, ["📄"]),
              el("span", { class: "picker-text" }, [el("span", { class: "picker-title" }, [p.title]), el("span", { class: "picker-path" }, [p.path])]),
            ],
          ),
        ),
      );
      picker.children[chosen]?.scrollIntoView({ block: "nearest" });
    };

    const choosePage = async (target) => {
      const range = trigger;
      picker.hidden = true;
      try {
        const { markdown } = await api(
          `/workspaces/${encodeURIComponent(workspace)}/link/${page.id.split("/").map(encodeURIComponent).join("/")}?target=${encodeURIComponent(target.id)}`,
        );
        textarea.setRangeText(markdown, range.start, range.end, "end");
        resize();
        textarea.focus();
      } catch (error) {
        notify(error.message, "error");
      }
    };

    // Applique une transformation du texte (niveau de liste, mise en forme) en gardant la sélection.
    const transform = (result) => {
      if (!result) return;
      textarea.value = result.value;
      textarea.setSelectionRange(result.start, result.end);
      resize();
    };

    // Tab sur la première ligne : l'élément rejoint, en sous-élément, l'élément de liste du bloc précédent.
    const indentUnderPrevious = async () => {
      const previous = page.sources[position - 1];
      if (position === 0 || previous === undefined || !isListLine(previous) || !isListLine(textarea.value)) return;
      const merged = `${previous}\n${indentAll(textarea.value, markerWidth(previous))}`;
      finished = true;
      const updated = await send({ action: "replace", position: position - 1, count: insert ? 1 : 2, markdown: merged });
      if (updated) reattach().edit(position - 1);
    };

    textarea.addEventListener("input", () => {
      resize();
      updateSlashMenu();
      updatePicker();
    });
    textarea.addEventListener("keydown", async (event) => {
      const pageCommand = insert && event.key === "Enter" && !event.shiftKey && textarea.value.trim().match(PAGE_COMMAND);
      if (pageCommand) {
        // « /page Titre » : crée directement une page enfant à cet endroit.
        event.preventDefault();
        finished = true;
        slashMenu.hidden = true;
        if (!(await createPage(position, pageCommand[1].trim()))) cancel();
        return;
      }
      if (!picker.hidden) {
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
          event.preventDefault();
          chosen = (chosen + (event.key === "ArrowDown" ? 1 : -1) + found.length) % found.length;
          updatePicker();
          return;
        }
        if ((event.key === "Enter" && !event.shiftKey) || event.key === "Tab") {
          event.preventDefault();
          choosePage(found[chosen]);
          return;
        }
        if (event.key === "Escape") {
          event.preventDefault();
          picker.hidden = true;
          return;
        }
      }
      const shortcut = (event.metaKey || event.ctrlKey) && !event.altKey ? event.key.toLowerCase() : null;
      const selection = () => ({ value: textarea.value, start: textarea.selectionStart, end: textarea.selectionEnd });
      if (shortcut === "b" || shortcut === "i" || shortcut === "k") {
        event.preventDefault();
        transform(shortcut === "k" ? makeLink(selection()) : toggleWrap(selection(), shortcut === "b" ? "**" : "*"));
        return;
      }
      if (event.key === "Tab" && slashMenu.hidden) {
        event.preventDefault();
        if (textarea.value.startsWith("```")) {
          textarea.setRangeText("  ", textarea.selectionStart, textarea.selectionEnd, "end");
          return;
        }
        const state = selection();
        const line = currentLine(state);
        if (event.shiftKey) transform(outdent(state, line));
        else if (line === 0) indentUnderPrevious();
        else transform(indent(state, line));
        return;
      }
      if (!slashMenu.hidden) {
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
          event.preventDefault();
          selected = (selected + (event.key === "ArrowDown" ? 1 : -1) + choices.length) % choices.length;
          updateSlashMenu();
          return;
        }
        if ((event.key === "Enter" && !event.shiftKey) || event.key === "Tab") {
          event.preventDefault();
          applyCommand(choices[selected]);
          return;
        }
        if (event.key === "Escape") {
          event.preventDefault();
          slashMenu.hidden = true;
          return;
        }
      }
      const code = textarea.value.startsWith("```") || textarea.value.startsWith("    ");
      if (event.key === "Escape") {
        event.preventDefault();
        finished = true;
        cancel();
      } else if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        finish({ save: true });
      } else if (event.key === "Enter" && event.shiftKey && textarea.value.startsWith(">")) {
        // Maj+Entrée dans un callout ou une citation : nouvelle ligne du même bloc.
        event.preventDefault();
        textarea.setRangeText("\n> ", textarea.selectionStart, textarea.selectionEnd, "end");
        resize();
      } else if (event.key === "Enter" && !event.shiftKey && !code) {
        event.preventDefault();
        if (ONLY_MARKER.test(textarea.value)) {
          // Entrée sur un élément de liste vide : on sort de la liste.
          textarea.value = "";
          resize();
          return;
        }
        // Entrée sur un bloc vide : il devient une ligne vide, comme dans Notion.
        if (!textarea.value.trim()) textarea.value = EMPTY_LINE;
        finish({ save: true, thenNew: true });
      } else if (event.key === "Backspace" && textarea.value === "") {
        // Effacer un bloc vide (ligne vide comprise) le supprime.
        event.preventDefault();
        finished = true;
        if (insert) cancel();
        else send({ action: "delete", position });
      }
    });
    textarea.addEventListener("blur", () => setTimeout(() => finish({ save: true }), 0));
    textarea.addEventListener("click", updatePicker);

    resize();
    textarea.focus();
    textarea.setSelectionRange(textarea.value.length, textarea.value.length);
    updateSlashMenu();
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
    el("button", { type: "button", class: "handle-button", title: "Ajouter un bloc ou une page en dessous", "aria-label": "Ajouter un bloc ou une page en dessous" }, ["+"]),
    el("button", { type: "button", class: "handle-button drag", draggable: "true", title: "Glisser pour déplacer, cliquer pour les actions", "aria-label": "Actions du bloc" }, ["⋮⋮"]),
  ]);
  const [addButton, menuButton] = handle.children;
  const menu = el("div", { class: "block-menu", role: "menu", hidden: true });
  container.append(handle, menu);
  let hovered = null;

  let hideTimer = null;
  container.addEventListener("mousemove", (event) => {
    clearTimeout(hideTimer);
    // Bouton enfoncé : début d'un glisser, le bloc visé ne doit plus changer.
    if (openEditor || !menu.hidden || event.buttons || event.target.closest(".block-handle")) return;
    // Dans la marge, on prend le bloc qui se trouve à la même hauteur.
    const block =
      event.target.closest("[data-block]") ??
      [...container.querySelectorAll(":scope > [data-block], :scope > .block-list > [data-block]")].find((b) => {
        const box = b.getBoundingClientRect();
        return event.clientY >= box.top && event.clientY <= box.bottom;
      });
    if (!block || !container.contains(block)) return;
    hovered = Number(block.dataset.block);
    const box = block.getBoundingClientRect();
    const origin = container.getBoundingClientRect();
    handle.style.top = `${box.top - origin.top}px`;
    handle.hidden = false;
  });
  // Un court délai laisse le temps d'atteindre la poignée.
  container.addEventListener("mouseleave", () => {
    hideTimer = setTimeout(() => menu.hidden && (handle.hidden = true), 400);
  });

  addButton.addEventListener("click", () => {
    handle.hidden = true;
    // Comme dans Notion : « + » ouvre le menu des blocs et pages à insérer.
    edit(hovered + 1, { insert: true, initial: "/" });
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

  // --- Glisser-déposer avec la poignée ⋮⋮ ---

  const dropLine = el("div", { class: "drop-line", hidden: true });
  container.append(dropLine);
  let dragged = null;
  let dropAt = null; // position d'insertion : avant le bloc dropAt (ou à la fin)

  const topLevelBlocks = () =>
    [...container.querySelectorAll(":scope > [data-block], :scope > .block-list > [data-block]")].sort(
      (a, b) => a.dataset.block - b.dataset.block,
    );

  let pressed = null;
  menuButton.addEventListener("mousedown", () => (pressed = hovered));

  menuButton.addEventListener("dragstart", (event) => {
    dragged = pressed ?? hovered;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(dragged));
    const block = blockElement(dragged);
    if (block) event.dataTransfer.setDragImage(block, 0, 0);
    requestAnimationFrame(() => block?.classList.add("dragging"));
  });

  container.addEventListener("dragover", (event) => {
    if (dragged === null) return;
    event.preventDefault();
    const blocks = topLevelBlocks();
    const index = blocks.findIndex((b) => {
      const box = b.getBoundingClientRect();
      return event.clientY < box.top + box.height / 2;
    });
    dropAt = index === -1 ? blocks.length : index;
    const origin = container.getBoundingClientRect();
    const reference = blocks[Math.min(dropAt, blocks.length - 1)].getBoundingClientRect();
    const y = dropAt < blocks.length ? reference.top : reference.bottom;
    dropLine.style.top = `${y - origin.top - 1}px`;
    dropLine.hidden = false;
  });

  container.addEventListener("drop", (event) => {
    if (dragged === null || dropAt === null) return;
    event.preventDefault();
    // Insérer avant dropAt revient, une fois le bloc retiré, à la position dropAt (ou dropAt - 1 s'il était au-dessus).
    const offset = (dropAt > dragged ? dropAt - 1 : dropAt) - dragged;
    const position = dragged;
    endDrag();
    if (offset !== 0) send({ action: "move", position, offset });
  });

  const endDrag = () => {
    blockElement(dragged ?? -1)?.classList.remove("dragging");
    dragged = null;
    dropAt = null;
    dropLine.hidden = true;
    handle.hidden = true;
  };
  menuButton.addEventListener("dragend", endDrag);

  // --- Clic sur un bloc : on le modifie ---

  container.addEventListener("click", (event) => {
    // Le titre d'un callout repliable sert à le replier, comme dans Obsidian.
    if (openEditor || event.target.closest("a, button, input, .block-handle, .block-menu, .block-editing, [data-callout-fold] > .callout-title")) return;
    if (window.getSelection()?.toString()) return; // une sélection de texte n'ouvre pas l'éditeur
    const block = event.target.closest("[data-block]");
    if (block && container.contains(block)) edit(Number(block.dataset.block));
  });

  // --- Cases à cocher : un clic coche ou décoche ---

  // (Celles d'un callout se cochent en modifiant le callout.)
  [...container.querySelectorAll(":scope > [data-block] input[type=checkbox], :scope > .block-list > [data-block] input[type=checkbox]")].filter((box) => !box.closest(".callout")).forEach((box) => {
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
    return {
      edit: (position, options) => window.requestAnimationFrame(() => currentInstance?.edit(position, options)),
      askPageTitle: (position, kind) => window.requestAnimationFrame(() => currentInstance?.askPageTitle(position, kind)),
      askPdfImport: (position) => window.requestAnimationFrame(() => currentInstance?.askPdfImport(position)),
    };
  }

  const instance = { edit, askPageTitle, askPdfImport };
  currentInstance = instance;
  return instance;
}

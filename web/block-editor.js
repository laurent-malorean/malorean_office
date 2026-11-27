// Édition bloc par bloc, comme dans Notion.
// Chaque bloc de premier niveau porte sa position (data-block) ; son Markdown est dans page.sources.
//
// L'éditeur, en parties : les règles de la saisie (block-model.js, sans écran, testées sans navigateur) ; l'envoi des
// opérations au serveur, refaites si la page a changé ailleurs (block-edits.js) ; la poignée de bloc (block-handle.js) ;
// ce qui se crée à l'endroit d'un bloc : page, carte, tableau, pièce jointe, PDF (block-create.js) ; et ce module :
// la saisie d'un bloc (zone de texte, menu « / », choix d'une page à lier, raccourcis).

import { pageUrl } from "./api-client.js";
import { dictatable, micPressed } from "./dictation-button.js";
import { el } from "./dom.js";
import { notify } from "./notify.js";
import { confirmDialog } from "./confirm.js";
import { currentLine, indent, makeLink, outdent, pastedLink, toggleWrap } from "./text-editing.js";
import * as rules from "./block-model.js";
import { blockEdits } from "./block-edits.js";
import { attachBlockHandle } from "./block-handle.js";
import { blockCreation } from "./block-create.js";
import { listenOutsideBlocks, pastedFiles } from "./file-drops.js";

let openEditor = null; // { dirty() }
let currentInstance = null;

// Des fichiers lâchés hors des blocs, ou collés hors d'une saisie, vont à la fin de la page affichée.
listenOutsideBlocks((files) => currentInstance?.attachAtEnd(files));

// Un choix d'une liste sous la saisie (menu « / », pages à lier) ; la souris le choisit sans faire perdre le focus.
function listItem(selected, choose, children) {
  const attrs = { class: `slash-item${selected ? " selected" : ""}`, role: "option", "aria-selected": String(selected) };
  return el("div", { ...attrs, onmousedown: (event) => (event.preventDefault(), choose()) }, children);
}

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

  const show = (shown) => ((openEditor = null), onChange(shown));
  const edits = blockEdits({ api, workspace, pageId: page.id, notify, onChange: show, confirm: confirmDialog });
  const send = (action) => edits.send(action, page);
  const create = blockCreation({
    api, workspace,
    page: () => page,
    insertEditorAt,
    setEditor: (editor) => (openEditor = editor),
    show: onChange,
    send,
  });

  // --- Éditeur d'un bloc : une zone de texte à la place du bloc ---

  function edit(position, { insert = false, initial = null } = {}) {
    const original = insert ? "" : page.sources[position];
    const shown = rules.shownFor(original);
    const target = insert ? null : blockElement(position);
    const textarea = el("textarea", {
      class: "block-textarea",
      rows: "1",
      spellcheck: "true",
      placeholder: "Écrivez, ou tapez « / » pour insérer un bloc ou une page",
      "aria-label": "Markdown du bloc",
    });
    textarea.value = initial ?? shown;
    const isListItem = target?.tagName === "LI" || (insert && rules.isListStart(textarea.value));
    const wrapper = el(isListItem && target ? "li" : "div", { class: "block-editing" }, [dictatable(textarea)]);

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
      const value = rules.toSave(textarea.value);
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
        next = rules.nextPosition(position, insert, page.sources.length, updated.sources.length);
        page = updated;
      } else {
        cancel();
        if (insert && !value.trim()) return;
      }
      if (thenNew) reattach().edit(next, { insert: true, initial: rules.continuation(value) });
    };

    // Annuler : on remet l'affichage tel qu'il était.
    const cancel = () => show(page);

    // --- Menu « / » ---

    const slashMenu = el("div", { class: "slash-menu", role: "listbox", "aria-label": "Insérer", hidden: true });
    wrapper.append(slashMenu);
    let choices = [];
    let selected = 0;

    const updateSlashMenu = () => {
      const query = rules.slashQuery(textarea.value);
      choices = query === null ? [] : rules.matchingCommands(query);
      slashMenu.hidden = choices.length === 0;
      selected = Math.min(selected, Math.max(0, choices.length - 1));
      slashMenu.replaceChildren(
        ...choices.map((command, i) =>
          listItem(i === selected, () => applyCommand(command), [el("span", { class: "slash-icon", "aria-hidden": "true" }, [command.icon]), command.label]),
        ),
      );
      slashMenu.children[selected]?.scrollIntoView({ block: "nearest" });
    };

    // Une commande qui crée quelque chose à cet endroit : un bloc existant (vide) est d'abord retiré.
    const replaceBy = async (open) => {
      finished = true;
      openEditor = null;
      if (insert) {
        wrapper.remove();
        open(create);
      } else if (await send({ action: "delete", position })) {
        open(reattach());
      }
    };

    const applyCommand = async (command) => {
      slashMenu.hidden = true;
      if (command.importPdf) return replaceBy((target) => target.askPdfImport(position));
      if (command.attach) {
        finished = true;
        create.pickFile(position, { replacing: !insert });
        return;
      }
      if (command.page) return replaceBy((target) => target.askPageTitle(position, command.page));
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
    let trigger = null; // { start, end, text } : texte « [[requête » à remplacer

    let asked = 0; // seule la réponse à la dernière saisie est affichée
    const updatePicker = async () => {
      const caret = textarea.selectionStart;
      const match = rules.linkQuery(textarea.value.slice(0, caret));
      const ask = ++asked;
      if (match?.text !== trigger?.text) {
        // Nouvelle saisie : l'ancienne liste disparaît, Entrée ne peut pas y choisir une page.
        found = [];
        picker.hidden = true;
      }
      let pages = [];
      if (match) {
        try {
          pages = await findPages(match.query);
        } catch {
          pages = []; // connexion perdue… : pas de liste, la saisie continue
        }
      }
      if (ask !== asked) return;
      found = pages.filter((p) => p.id !== page.id).slice(0, 8);
      trigger = match ? { start: match.start, end: caret, text: match.text } : null;
      picker.hidden = found.length === 0;
      chosen = Math.min(chosen, Math.max(0, found.length - 1));
      picker.replaceChildren(
        ...found.map((p, i) =>
          listItem(i === chosen, () => choosePage(p), [
            el("span", { class: "slash-icon", "aria-hidden": "true" }, ["📄"]),
            el("span", { class: "picker-text" }, [el("span", { class: "picker-title" }, [p.title]), el("span", { class: "picker-path" }, [p.path])]),
          ]),
        ),
      );
      picker.children[chosen]?.scrollIntoView({ block: "nearest" });
    };

    const choosePage = async (target) => {
      const range = trigger;
      picker.hidden = true;
      try {
        const { markdown } = await api(
          `${pageUrl(workspace, "link", page.id)}?target=${encodeURIComponent(target.id)}`,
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
      const merged = position > 0 ? rules.underPrevious(page.sources[position - 1], textarea.value) : null;
      if (!merged) return;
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
      const pageTitle = insert && event.key === "Enter" && !event.shiftKey && rules.pageCommand(textarea.value);
      if (pageTitle) {
        // « /page Titre » : crée directement une page enfant à cet endroit.
        event.preventDefault();
        finished = true;
        slashMenu.hidden = true;
        if (!(await create.createPage(position, pageTitle))) cancel();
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
      } else if (event.key === "Enter" && !event.shiftKey && !rules.isCode(textarea.value) && !rules.isTable(textarea.value)) {
        event.preventDefault();
        if (rules.isEmptyListItem(textarea.value)) {
          // Entrée sur un élément de liste vide : on sort de la liste.
          textarea.value = "";
          resize();
          return;
        }
        // Entrée sur un bloc vide : il devient une ligne vide, comme dans Notion.
        if (!textarea.value.trim()) textarea.value = rules.EMPTY_LINE;
        finish({ save: true, thenNew: true });
      } else if (event.key === "Backspace" && textarea.value === "") {
        // Effacer un bloc vide (ligne vide comprise) le supprime.
        event.preventDefault();
        finished = true;
        if (insert) cancel();
        else send({ action: "delete", position });
      }
    });
    // Coller une adresse : un lien. Coller des fichiers : à la place d'un nouveau bloc vide, sinon après le bloc,
    // enregistré d'abord.
    textarea.addEventListener("paste", async (event) => {
      const state = { value: textarea.value, start: textarea.selectionStart, end: textarea.selectionEnd };
      const link = pastedLink(state, event.clipboardData?.getData("text/plain") ?? "");
      if (link) return event.preventDefault(), transform(link);
      const files = pastedFiles(event);
      if (!files) return;
      const replacing = insert && !textarea.value.trim();
      if (replacing) finished = true;
      else await finish({ save: true });
      create.uploadFiles(replacing ? position : position + 1, files);
    });
    textarea.addEventListener("blur", () => setTimeout(() => !micPressed(textarea) && finish({ save: true }), 0));
    textarea.addEventListener("click", updatePicker);

    resize();
    textarea.focus();
    textarea.setSelectionRange(textarea.value.length, textarea.value.length);
    updateSlashMenu();
  }

  function blockElement(position) {
    return container.querySelector(`[data-block="${position}"]`); // un bloc de premier niveau, même dans une colonne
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

  attachBlockHandle(container, blockElement, {
    busy: () => openEditor !== null,
    add: (position) => edit(position, { insert: true, initial: "/" }),
    edit: (position) => edit(position),
    insertAbove: (position) => edit(position, { insert: true }),
    newPageBelow: (position) => create.askPageTitle(position + 1),
    move: (position, offset) => send({ action: "move", position, offset }),
    remove: (position) => send({ action: "delete", position }),
    last: () => page.sources.length - 1,
    dropFiles: (position, files) => create.uploadFiles(position, files),
  });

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
  [...container.querySelectorAll("[data-block] input[type=checkbox]")].filter((box) => !box.closest(".callout")).forEach((box) => {
    box.disabled = false;
    box.addEventListener("change", () => {
      const position = Number(box.closest("[data-block]").dataset.block);
      send({ action: "replace", position, markdown: rules.toggleCheckbox(page.sources[position], box.checked) });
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

  // Des fichiers lâchés ou collés ailleurs sur la page vont à la fin.
  const attachAtEnd = (files) => container.isConnected && !openEditor && create.uploadFiles(page.sources.length, files);

  const instance = { edit, attachAtEnd, askPageTitle: create.askPageTitle, askPdfImport: create.askPdfImport };
  currentInstance = instance;
  return instance;
}

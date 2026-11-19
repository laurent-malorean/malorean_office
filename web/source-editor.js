// Modification de tout le Markdown d'une page, dans une zone de texte.

import { pageUrl } from "./api-client.js";
import { dictatable } from "./dictation-button.js";
import { el } from "./dom.js";

let current = null; // éditeur ouvert : { dirty() }

export function hasUnsavedChanges() {
  return current?.dirty() ?? false;
}

export function isSourceEditorOpen() {
  return current !== null;
}

export function closeSourceEditor() {
  current = null;
}

export async function openSourceEditor({ api, workspace, pageId, title, container, onClose }) {
  const path = pageUrl(workspace, "source", pageId);
  let source = await api(path);
  const textarea = el("textarea", { class: "source-textarea", spellcheck: "false", "aria-label": "Markdown de la page" });
  textarea.value = source.markdown;
  const status = el("p", { class: "editor-status", role: "status" });
  const save = el("button", { type: "button", class: "button primary" }, ["Enregistrer"]);
  const cancel = el("button", { type: "button", class: "button" }, ["Annuler"]);
  const toolbar = el("div", { class: "editor-toolbar" }, [save, cancel, el("span", { class: "editor-hint" }, ["⌘S / Ctrl S pour enregistrer, Échap pour annuler"])]);

  const editor = { dirty: () => textarea.value !== source.markdown };
  current = editor;

  const resize = () => {
    textarea.style.height = "auto";
    textarea.style.height = `${textarea.scrollHeight + 2}px`;
  };

  const close = () => {
    if (editor.dirty() && !confirm("Abandonner les modifications non enregistrées ?")) return;
    current = null;
    onClose();
  };

  const submit = async () => {
    save.disabled = true;
    status.className = "editor-status";
    status.textContent = "Enregistrement…";
    try {
      source = await api(path, { method: "PUT", body: { markdown: textarea.value, version: source.version } });
      current = null;
      onClose();
    } catch (error) {
      status.className = "editor-status error";
      status.replaceChildren(error.message);
      if (error.status === 409) {
        status.append(
          " ",
          el("button", {
            type: "button",
            class: "button",
            onclick: async () => {
              if (!confirm("Remplacer votre texte par la version enregistrée ? Vos modifications seront perdues.")) return;
              source = await api(path);
              textarea.value = source.markdown;
              resize();
              status.textContent = "Version enregistrée rechargée.";
              status.className = "editor-status";
              textarea.focus();
            },
          }, ["Recharger la version enregistrée"]),
        );
      }
    } finally {
      save.disabled = false;
    }
  };

  save.addEventListener("click", submit);
  cancel.addEventListener("click", close);
  textarea.addEventListener("input", resize);
  const root = el("div", { class: "source-editor" }, [el("h1", {}, [title]), toolbar, dictatable(textarea), status]);
  // Raccourcis valables partout dans l'éditeur, pas seulement dans la zone de texte.
  root.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      submit();
    } else if (event.key === "Escape") {
      event.preventDefault();
      close();
    } else if (event.key === "Tab" && event.target === textarea) {
      event.preventDefault();
      textarea.setRangeText("  ", textarea.selectionStart, textarea.selectionEnd, "end");
      resize();
    }
  });

  container.replaceChildren(root);
  resize();
  textarea.focus();
}

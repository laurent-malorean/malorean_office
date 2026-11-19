// La corbeille d'un workspace : restaurer une page, ou la supprimer définitivement (une ou plusieurs à la fois).

import { workspaceUrl } from "./api-client.js";
import { confirmDialog } from "./confirm.js";
import { el, pageHref } from "./dom.js";
import { notify } from "./notify.js";
import { hideOutline } from "./outline.js";
import { breadcrumb, content, hidePageButtons, trashLink } from "./shell.js";

export const TRASH = ":corbeille";

export async function renderTrash(api, workspace) {
  const entries = await api(workspaceUrl(workspace, `trash`));
  document.title = "Corbeille";
  hidePageButtons();
  hideOutline();
  trashLink.classList.add("current");
  breadcrumb.replaceChildren(el("span", { class: "crumb current" }, ["Corbeille"]));
  const restore = async (entry) => {
    try {
      const page = await api(workspaceUrl(workspace, `trash/${encodeURIComponent(entry.id)}/restore`), { method: "POST" });
      const moved = page.id !== entry.original;
      notify(moved ? `« ${page.title} » restaurée sous la page principale (sa page parente est absente).` : `« ${page.title} » restaurée.`);
      location.hash = pageHref(workspace, page.id);
    } catch (error) {
      notify(error.message, "error");
    }
  };
  // Suppression définitive, après confirmation ; puis la corbeille est réaffichée.
  const purge = async (chosen) => {
    const ok = await confirmDialog({
      title: "Supprimer définitivement ?",
      message:
        chosen.length === 1
          ? `« ${chosen[0].title} » sera supprimée définitivement, avec ${chosen[0].pages > 1 ? "ses pages enfants et " : ""}ses pièces jointes. Cette action est irréversible.`
          : `${chosen.length} pages seront supprimées définitivement, avec leurs pages enfants et leurs pièces jointes. Cette action est irréversible.`,
      confirm: "Supprimer définitivement",
    });
    if (!ok) return;
    try {
      await api(workspaceUrl(workspace, `trash/purge`), { method: "POST", body: { ids: chosen.map((e) => e.id) } });
      notify(chosen.length === 1 ? `« ${chosen[0].title} » est supprimée définitivement.` : `${chosen.length} pages supprimées définitivement.`);
    } catch (error) {
      notify(error.message, "error");
    }
    await renderTrash(api, workspace);
  };

  // Sélection : une case par page, et une case « Tout sélectionner ».
  const selected = new Set();
  const boxes = new Map();
  const selectAll = el("input", { type: "checkbox", class: "trash-select-all", "aria-label": "Tout sélectionner" });
  const bulkDelete = el("button", { type: "button", class: "button danger trash-bulk-delete", disabled: true }, ["Supprimer la sélection"]);
  const refreshSelection = () => {
    bulkDelete.disabled = selected.size === 0;
    bulkDelete.textContent = selected.size ? `Supprimer la sélection (${selected.size})` : "Supprimer la sélection";
    selectAll.checked = selected.size > 0 && selected.size === entries.length;
    selectAll.indeterminate = selected.size > 0 && selected.size < entries.length;
  };
  selectAll.addEventListener("change", () => {
    for (const [entry, box] of boxes) {
      box.checked = selectAll.checked;
      if (selectAll.checked) selected.add(entry);
      else selected.delete(entry);
    }
    refreshSelection();
  });
  bulkDelete.addEventListener("click", () => purge([...selected]));

  content.replaceChildren(
    el("h1", {}, ["Corbeille"]),
    el("p", { class: "trash-intro" }, ["Les pages supprimées restent ici avec leurs pages enfants. Restaurer une page la remet à sa place, ou sous la page principale si sa page parente n'existe plus. Supprimer une page l'efface définitivement."]),
    ...(entries.length
      ? [el("div", { class: "trash-toolbar" }, [el("label", { class: "trash-select" }, [selectAll, "Tout sélectionner"]), bulkDelete])]
      : []),
    entries.length
      ? el(
          "ul",
          { class: "trash-list" },
          entries.map((entry) => {
            const box = el("input", { type: "checkbox", "aria-label": `Sélectionner ${entry.title}` });
            box.addEventListener("change", () => {
              if (box.checked) selected.add(entry);
              else selected.delete(entry);
              refreshSelection();
            });
            boxes.set(entry, box);
            return el("li", { class: "trash-item" }, [
              box,
              el("div", { class: "trash-info" }, [
                el("div", { class: "trash-title" }, [entry.title]),
                el("div", { class: "trash-meta" }, [
                  `Supprimée le ${new Date(entry.deleted_at).toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" })}`,
                  entry.pages > 1 ? ` · avec ${entry.pages - 1} page${entry.pages > 2 ? "s" : ""} enfant${entry.pages > 2 ? "s" : ""}` : "",
                  ` · était : ${entry.original}`,
                ]),
              ]),
              el("button", { type: "button", class: "button trash-restore", onclick: () => restore(entry) }, ["Restaurer"]),
              el("button", { type: "button", class: "button danger trash-delete", onclick: () => purge([entry]) }, ["Supprimer"]),
            ]);
          }),
        )
      : el("p", { class: "empty" }, ["La corbeille est vide."]),
  );
}

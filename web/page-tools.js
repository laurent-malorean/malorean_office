// Les outils d'une page : la déplacer sous une autre page, ses versions (en ouvrir une, la restaurer).

import { pageUrl, workspaceUrl } from "./api-client.js";
import { confirmDialog } from "./confirm.js";
import { $, el, pageHref } from "./dom.js";
import { notify } from "./notify.js";
import { renderBlocks } from "./render.js";
import { content, editButton, historyButton, moveButton } from "./shell.js";

// Restaure une version enregistrée, après une confirmation par saisie (pas de clic fait sans y penser).
async function restoreVersion({ api, route }, workspace, page, version) {
  const sure = await confirmDialog({
    title: "Voulez-vous restaurer cette version ?",
    message: "La page reprendra le contenu de cette version ; l'état actuel reste dans l'historique.",
    confirm: "OK",
    type: "OUI",
  });
  if (!sure) return;
  try {
    await api(pageUrl(workspace, `versions/${version.id}/restore`, page.id), { method: "POST", body: { version: page.version } });
    notify("Version restaurée.");
  } catch (error) {
    notify(error.message, "error");
  }
  route();
}

// route : réaffiche la page à l'adresse courante.
export function createPageTools({ api, route }) {
  const movePicker = $("move-picker");
  const historyList = $("history-list");

  function openMovePicker(workspace, page, root) {
    const input = movePicker.querySelector("input");
    const options = movePicker.querySelector(".move-options");
    const parentId = page.id.split("/").slice(0, -1).join("/");
    // Ni la page elle-même, ni ses sous-pages, ni sa page parente actuelle (rien ne changerait).
    const allowed = (p) => p.id !== page.id && !p.id.startsWith(`${page.id}/`) && p.id !== parentId;
    let asked = 0; // seule la réponse à la dernière saisie est affichée
    const move = async (destination) => {
      movePicker.hidden = true;
      try {
        const moved = await api(pageUrl(workspace, "move", page.id), {
          method: "POST",
          body: { parent: destination.id },
        });
        notify(`« ${moved.title} » est rangée sous « ${destination.title} ».`);
        location.hash = pageHref(workspace, moved.id);
      } catch (error) {
        notify(error.message, "error");
      }
    };
    const show = async () => {
      const ask = ++asked;
      let found;
      try {
        found = await api(workspaceUrl(workspace, `find?q=${encodeURIComponent(input.value)}&limit=40`));
      } catch (error) {
        return notify(error.message, "error");
      }
      if (ask !== asked) return;
      found = found.filter(allowed).slice(0, 30);
      options.replaceChildren(
        ...(found.length
          ? found.map((p) =>
              el("button", { type: "button", role: "option", class: "move-option", onclick: () => move(p) }, [
                el("span", { class: "move-title" }, [p.title]),
                ...(p.path ? [el("span", { class: "move-path" }, [p.path])] : []),
              ]),
            )
          : [el("div", { class: "history-empty" }, ["Aucune page."])]),
      );
    };
    input.value = "";
    input.oninput = show;
    input.onkeydown = (event) => {
      if (event.key === "Escape") movePicker.hidden = true;
      if (event.key === "Enter") options.querySelector(".move-option")?.click();
    };
    movePicker.onclick = (event) => event.stopPropagation();
    show();
    movePicker.hidden = false;
    input.focus();
  }

  const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" });

  async function openHistory(workspace, page, root) {
    historyList.replaceChildren(el("div", { class: "history-empty" }, ["Chargement…"]));
    historyList.hidden = false;
    try {
      const versions = await api(pageUrl(workspace, "history", page.id));
      historyList.replaceChildren(
        ...(versions.length
          ? versions.map((version) =>
              el("button", { type: "button", role: "menuitem", class: "history-item", onclick: () => showOldVersion(workspace, page, root, version) }, [
                el("span", { class: "history-date" }, [dateFormat.format(new Date(version.date))]),
                el("span", { class: "history-author" }, [version.author]),
                el("span", { class: "history-message" }, [version.message]),
              ]),
            )
          : [el("div", { class: "history-empty" }, ["Aucune version enregistrée pour l'instant."])]),
      );
    } catch (error) {
      historyList.replaceChildren(el("div", { class: "history-empty" }, [error.message]));
    }
  }

  async function showOldVersion(workspace, page, root, version) {
    historyList.hidden = true;
    movePicker.hidden = true;
    let old;
    try {
      old = await api(pageUrl(workspace, `versions/${version.id}`, page.id));
    } catch (error) {
      notify(error.message, "error");
      return;
    }
    const restore = () => restoreVersion({ api, route }, workspace, page, version);
    editButton.hidden = true;
    content.replaceChildren(
      el("div", { class: "old-version-banner", role: "status" }, [
        el("span", {}, [`Version du ${dateFormat.format(new Date(version.date))}, par ${version.author}.`]),
        el("button", { type: "button", onclick: restore }, ["Restaurer cette version"]),
        el("button", { type: "button", onclick: () => route() }, ["Revenir à la page actuelle"]),
      ]),
      el("h1", { class: "page-title" }, [old.title]),
      el("div", { class: "blocks old-version" }, renderBlocks(old.blocks, { workspace, page })),
    );
  }

  // Les boutons « Déplacer » et « Historique » de la page affichée ; un second clic ferme la liste.
  function attach(workspace, page, root) {
    moveButton.hidden = page.id === root.id; // la page principale ne se déplace pas
    moveButton.onclick = (event) => {
      event.stopPropagation();
      if (movePicker.hidden) openMovePicker(workspace, page, root);
      else movePicker.hidden = true;
    };
    historyButton.onclick = (event) => {
      event.stopPropagation();
      if (historyList.hidden) openHistory(workspace, page, root);
      else historyList.hidden = true;
    };
  }

  function closePickers() {
    historyList.hidden = true;
    movePicker.hidden = true;
  }

  return { attach, closePickers };
}

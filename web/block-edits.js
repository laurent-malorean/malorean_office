// Éditeur de blocs : envoyer une opération sur un bloc (insert, replace, delete, move) avec la version de la page
// affichée. Si la page a changé ailleurs (une IA, Obsidian, un autre onglet), l'opération est refaite sur sa nouvelle
// version (rebase-edit.js) : rien de ce qui a été saisi n'est perdu. Supprimer un bloc modifié ailleurs entre-temps
// effacerait ce changement : c'est demandé d'abord (confirm).

import { rebaseEdit } from "./rebase-edit.js";

export function blockEdits({ api, workspace, pageId, notify, onChange, confirm = async () => false }) {
  const pagePath = pageId.split("/").map(encodeURIComponent).join("/");
  const blocksUrl = `/workspaces/${encodeURIComponent(workspace)}/blocks/${pagePath}`;
  const pageUrl = `/workspaces/${encodeURIComponent(workspace)}/pages/${pagePath}`;

  // La page renvoyée par le serveur, montrée (onChange) ; null si l'opération n'a pas été faite.
  async function send(action, page) {
    try {
      const updated = await api(blocksUrl, { method: "POST", body: { ...action, version: page.version } });
      onChange(updated);
      return updated;
    } catch (error) {
      if (error.status === 409) return sendAgain(action, page);
      notify(error.message, "error");
      return null;
    }
  }

  async function sendAgain(action, page) {
    try {
      const fresh = await api(pageUrl);
      const rebased = rebaseEdit(action, page.sources, fresh.sources);
      if (!rebased) {
        notify("La page a changé ailleurs : ce bloc n'y est plus tel quel, rien n'a été fait.", "error");
        onChange(fresh);
        return null;
      }
      if (rebased.changed && action.action === "delete") {
        const sure = await confirm({
          title: "Supprimer ce bloc ?",
          message: "Ce bloc a été modifié ailleurs entre-temps : le supprimer effacera aussi ce changement.",
          confirm: "Supprimer",
        });
        if (!sure) {
          notify("Le bloc modifié ailleurs est gardé.");
          onChange(fresh);
          return null;
        }
      }
      const updated = await api(blocksUrl, { method: "POST", body: { ...rebased.edit, version: fresh.version } });
      notify(rebased.kept
        ? "Ce bloc avait changé ailleurs : votre texte est gardé juste avant lui."
        : rebased.changed && action.action === "move"
          ? "Ce bloc avait changé ailleurs : il est déplacé avec ses changements."
          : "La page avait changé ailleurs : votre modification est faite sur sa nouvelle version.");
      onChange(updated);
      return updated;
    } catch (error) {
      notify(error.message, "error");
      return null;
    }
  }

  return { send, reload: () => api(pageUrl) };
}

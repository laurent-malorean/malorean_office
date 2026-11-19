// Fenêtre de confirmation (modale) : rend true si l'action est confirmée, false sinon (Annuler, Échap, clic à côté).

import { el } from "./dom.js";

export function confirmDialog({ title, message, confirm }) {
  return new Promise((resolve) => {
    const cancelButton = el("button", { type: "button", class: "button" }, ["Annuler"]);
    const confirmButton = el("button", { type: "button", class: "button danger" }, [confirm]);
    const dialog = el("dialog", { class: "confirm", "aria-labelledby": "confirm-title" }, [
      el("h2", { id: "confirm-title" }, [title]),
      el("p", {}, [message]),
      el("div", { class: "confirm-actions" }, [cancelButton, confirmButton]),
    ]);
    const close = (confirmed) => {
      dialog.close();
      dialog.remove();
      resolve(confirmed);
    };
    cancelButton.addEventListener("click", () => close(false));
    confirmButton.addEventListener("click", () => close(true));
    dialog.addEventListener("cancel", (event) => (event.preventDefault(), close(false)));
    dialog.addEventListener("click", (event) => event.target === dialog && close(false)); // clic sur le fond
    document.body.append(dialog);
    dialog.showModal();
    cancelButton.focus(); // action irréversible : le choix par défaut est d'annuler
  });
}

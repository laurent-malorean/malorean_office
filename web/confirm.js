// Fenêtre de confirmation (modale) : rend true si l'action est confirmée, false sinon (Annuler, Échap, clic à côté).

import { el } from "./dom.js";
import { closeModal, modalDialog, openModal } from "./modal.js";
import { typedWord } from "./confirm-typing.js";

// Avec `type` (un mot à taper, « OUI »), le bouton de confirmation reste inactif tant que le mot n'est pas saisi.
export function confirmDialog({ title, message, confirm, type }) {
  return new Promise((resolve) => {
    const cancelButton = el("button", { type: "button", class: "button" }, ["Annuler"]);
    const confirmButton = el("button", { type: "button", class: "button danger" }, [confirm]);
    const input = type && el("input", { type: "text", class: "confirm-input", "aria-label": `Tapez ${type} pour confirmer`, autocomplete: "off" });
    if (input) {
      confirmButton.disabled = true;
      input.addEventListener("input", () => (confirmButton.disabled = !typedWord(input.value, type)));
      input.addEventListener("keydown", (event) => event.key === "Enter" && !confirmButton.disabled && close(true));
    }
    const typing = input ? [el("p", { class: "confirm-type" }, [`Pour confirmer, tapez ${type} :`]), input] : [];
    const dialog = modalDialog({ class: "confirm", "aria-labelledby": "confirm-title" }, [
      el("h2", { id: "confirm-title" }, [title]),
      el("p", {}, [message]),
      ...typing,
      el("div", { class: "confirm-actions" }, [cancelButton, confirmButton]),
    ], () => close(false)); // un clic sur le fond annule
    const close = (confirmed) => {
      closeModal(dialog);
      dialog.remove();
      resolve(confirmed);
    };
    cancelButton.addEventListener("click", () => close(false));
    confirmButton.addEventListener("click", () => close(true));
    dialog.addEventListener("cancel", (event) => (event.preventDefault(), close(false)));
    document.body.append(dialog);
    openModal(dialog);
    (input ?? cancelButton).focus(); // sans saisie, action irréversible : le choix par défaut est d'annuler
  });
}

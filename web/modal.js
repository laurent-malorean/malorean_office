// Les fenêtres du wiki (<dialog> modales : carte de Kanban, action du CRM, confirmation) : créées pareil, ouvertes pareil,
// et un clic sur le fond les ferme.

import { el } from "./dom.js";

// attributes : la classe et l'étiquette de la fenêtre ; onBackdrop() : un clic sur le fond (hors de la fenêtre).
export function modalDialog(attributes, children, onBackdrop) {
  const dialog = el("dialog", attributes, children);
  dialog.addEventListener("click", (event) => event.target === dialog && onBackdrop());
  return dialog;
}

// Ouvre la fenêtre si elle ne l'est pas déjà (la rouvrir lèverait une erreur).
export const openModal = (dialog) => {
  if (!dialog.open) dialog.showModal();
};

export const closeModal = (dialog) => dialog.open && dialog.close();

// Ce que plusieurs écrans se partagent : le contenu, le fil d'Ariane, les boutons d'une page.

import { $, el, pageHref } from "./dom.js";

export const content = $("content");
export const breadcrumb = $("breadcrumb");
export const editButton = $("edit-button");
export const historyButton = $("history-button");
export const moveButton = $("move-button");
export const downloadLink = $("download-link");
export const deleteButton = $("delete-button");
export const trashLink = $("trash-link");
export const dayLink = $("day-link");
export const offlineButton = $("offline-button");

// Les boutons d'une page qu'on peut modifier : cachés sur une copie hors connexion, une erreur, la corbeille.
export function hidePageButtons() {
  for (const button of [editButton, deleteButton, historyButton, moveButton, downloadLink, offlineButton]) button.hidden = true;
}

// Fil d'Ariane : un clic sur un élément mène directement à sa page. Sur téléphone, seuls le retour à la page
// parente (‹) et le titre de la page se montrent ; un toucher sur le titre montre le chemin complet.
export function renderBreadcrumb(workspace, items) {
  const parent = items.at(-2);
  breadcrumb.classList.remove("expanded");
  breadcrumb.replaceChildren(
    ...(parent ? [el("a", { class: "parent-link", href: pageHref(workspace, parent.id), "aria-label": `Page parente : ${parent.title}`, title: parent.title }, ["‹"])] : []),
    ...items.flatMap((item, i) => {
      const node =
        i === items.length - 1
          ? el("span", { class: "crumb current" }, [item.title])
          : el("a", { class: "crumb", href: pageHref(workspace, item.id) }, [item.title]);
      return i === 0 ? [node] : [el("span", { class: "sep" }, ["/"]), node];
    }),
  );
}

export function renderError(message) {
  breadcrumb.replaceChildren();
  hidePageButtons();
  content.replaceChildren(el("h1", {}, ["Erreur"]), el("p", { class: "error" }, [message]), el("p", {}, [el("a", { href: "#/" }, ["Retour à l'accueil"])]));
}

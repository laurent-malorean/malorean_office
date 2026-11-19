// Le champ de recherche du wiki (une personne, une action, une carte…) : ce qu'on y tape filtre l'écran, sans compter
// majuscules ni accents (text-search.js). what : ce qu'on cherche, avec son article (« une carte ») ; onInput() est appelé
// à chaque frappe (sans lui, l'appelant écoute lui-même).

import { el } from "./dom.js";

export function searchBox(what, onInput) {
  const input = el("input", { class: "search-input", type: "search", placeholder: `Rechercher ${what}`, "aria-label": `Rechercher ${what}` });
  if (onInput) input.addEventListener("input", onInput);
  return input;
}

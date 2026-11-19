// Une saisie sur une ligne, commune à l'ajout d'une carte, à l'ajout rapide d'une action et au nom d'une nouvelle fiche :
// Entrée valide le texte (non vide), Échap l'abandonne.

import { el } from "./dom.js";

// Ce que fait une touche : valider le texte (Entrée, champ non vide), abandonner (Échap), ou rien (null).
export function lineKey(key, value) {
  if (key === "Enter") return value.trim() ? { type: "enter", text: value.trim() } : null;
  return key === "Escape" ? { type: "escape" } : null;
}

// className : la classe du champ ; label : son étiquette (aussi son texte d'aide) ; onEnter(texte, champ) ; onEscape(champ) ;
// stopEscape : Échap ne remonte pas (dans une fenêtre, seule la saisie se ferme).
export function lineInput({ className, label, value = "", onEnter, onEscape, stopEscape = false }) {
  const input = el("input", { class: className, type: "text", "aria-label": label, placeholder: label, autocomplete: "off", value });
  input.addEventListener("keydown", (event) => {
    const action = lineKey(event.key, input.value);
    if (!action) return;
    event.preventDefault();
    if (action.type === "enter") return onEnter(action.text, input);
    if (stopEscape) event.stopPropagation();
    onEscape(input);
  });
  return input;
}

// Dictée : le bouton micro qu'on accroche à un champ de texte. Le texte dicté s'insère à la position du curseur
// (dictation-model.js), le texte provisoire s'affiche sous le champ sans y entrer. Une seule dictée à la fois dans la page.

import { el } from "./dom.js";
import { webSpeechEngine } from "./dictation-engines.js";
import { insertDictated } from "./dictation-model.js";
import { notify } from "./notify.js";

let active = null; // la dictée en cours : { stop() }
const pressed = new WeakSet(); // les champs dont le bouton micro est en train d'être pressé

// Le bouton micro d'un champ est-il en train d'être pressé ? Sur un écran tactile, appuyer peut sortir le focus du champ : un
// écran qui enregistre un champ quand il perd le focus (un bloc de page) ne doit pas le faire pour cette raison.
export const micPressed = (textarea) => pressed.has(textarea);

// Le champ avec son bouton micro, à poser à sa place ; le champ lui-même reste celui qu'on lit et écoute. Sans moteur de
// dictée dans le navigateur, c'est le champ tel quel. lang : la langue dictée (celle de l'interface).
export function dictatable(textarea, { engine = webSpeechEngine(), lang = "fr-FR" } = {}) {
  if (!engine) return textarea;
  const button = el("button", { type: "button", class: "dictation-button", "aria-pressed": "false", "aria-label": "Dicter", title: "Dicter" }, ["🎤"]);
  const interim = el("div", { class: "dictation-interim", "aria-live": "polite" });
  const me = { stop: () => engine.stop() };

  // Le bouton ne prend pas le focus : le champ garde son curseur, sa sélection, et ses propres réactions au blur. Si le
  // focus part quand même (écran tactile), il revient au champ au relâchement.
  let hadFocus = false;
  const release = () => {
    pressed.delete(textarea);
    if (hadFocus && document.activeElement !== textarea) textarea.focus({ preventScroll: true });
    hadFocus = false;
  };
  button.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    hadFocus = document.activeElement === textarea;
    pressed.add(textarea);
    try {
      button.setPointerCapture(event.pointerId); // le relâchement arrive ici, même si le doigt a glissé
    } catch {
      /* pas de capture possible : le délai ci-dessous suffit */
    }
    setTimeout(() => pressed.delete(textarea), 1000);
  });
  button.addEventListener("mousedown", (event) => event.preventDefault());
  button.addEventListener("pointerup", release);
  button.addEventListener("pointercancel", release);

  function listening(on) {
    button.setAttribute("aria-pressed", String(on));
    const label = on ? "Arrêter la dictée" : "Dicter";
    button.setAttribute("aria-label", label);
    button.title = label;
    button.classList.toggle("listening", on);
  }

  function insert(text) {
    if (!textarea.isConnected) return engine.stop(); // le champ a été redessiné : on ne dicte plus dans le vide
    const { value, caret } = insertDictated(textarea.value, textarea.selectionStart, textarea.selectionEnd, text);
    textarea.value = value;
    textarea.setSelectionRange(caret, caret);
    textarea.dispatchEvent(new Event("input", { bubbles: true })); // comme une frappe : redimensionnement, brouillon…
  }

  button.addEventListener("click", () => {
    if (button.getAttribute("aria-pressed") === "true") return engine.stop();
    active?.stop();
    listening(true);
    active = me;
    engine.start({
      lang,
      onInterim: (text) => (interim.textContent = text),
      onFinal: insert,
      onEnd: () => {
        listening(false);
        interim.textContent = "";
        if (active === me) active = null;
      },
      onError: (message) => notify(message, "error"),
    });
  });

  return el("div", { class: "dictation-field" }, [textarea, button, interim]);
}

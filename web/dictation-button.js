// Dictée : le bouton micro qu'on accroche à un champ de texte. Le texte dicté s'insère à la position du curseur
// (dictation-model.js), le texte provisoire s'affiche sous le champ sans y entrer. Une seule dictée à la fois dans la page.

import { el } from "./dom.js";
import { webSpeechEngine } from "./dictation-engines.js";
import { insertDictated } from "./dictation-model.js";
import { notify } from "./notify.js";

let active = null; // la dictée en cours : { stop() }
const NO_MIC_AFTER = 6000; // ms sans micro ouvert ni texte : on dit quoi vérifier
const NO_MIC =
  "Le micro ne s'est pas ouvert : vérifiez que la dictée est activée (Réglages › Général › Clavier) et que le navigateur a le droit d'utiliser le micro.";
const pressed = new WeakSet(); // les champs dont le bouton micro est en train d'être pressé

// Le bouton micro d'un champ est-il en train d'être pressé ? Sur un écran tactile, appuyer peut sortir le focus du champ : un
// écran qui enregistre un champ quand il perd le focus (un bloc de page) ne doit pas le faire pour cette raison.
export const micPressed = (textarea) => pressed.has(textarea);

// Le champ avec son bouton micro, à poser à sa place ; le champ lui-même reste celui qu'on lit et écoute. Sans moteur de
// dictée dans le navigateur, c'est le champ tel quel. lang : la langue dictée (celle de l'interface).
export function dictatable(textarea, { engine = webSpeechEngine(), lang = "fr-FR" } = {}) {
  if (!engine) return textarea;
  const button = el("button", { type: "button", class: "dictation-button", "aria-pressed": "false", "aria-label": "Dicter", title: "Dicter" }, ["🎤"]);
  // L'état est sous le champ, pas dans un message en bas de l'écran : le clavier d'un téléphone le cacherait.
  const status = el("div", { class: "dictation-status", "aria-live": "polite" });
  const interim = el("div", { class: "dictation-interim", "aria-live": "polite" });
  const me = { stop: () => engine.stop() };
  let noMicTimer = null;
  let failed = false;
  const say = (text, error = false) => {
    status.textContent = text;
    status.classList.toggle("error", error);
  };

  // Le bouton ne prend pas le focus : le champ garde son curseur, sa sélection, et ses propres réactions au blur. Si le
  // focus part quand même (écran tactile), il revient au champ au relâchement.
  let hadFocus = false;
  const release = () => {
    pressed.delete(textarea);
    if (hadFocus && document.activeElement !== textarea) textarea.focus({ preventScroll: true });
    hadFocus = false;
  };
  button.addEventListener("pointerdown", () => {
    hadFocus = document.activeElement === textarea;
    pressed.add(textarea);
    setTimeout(() => pressed.delete(textarea), 1000); // le relâchement peut ne jamais arriver ici : on ne reste pas « pressé »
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
    failed = false;
    say("Démarrage de la dictée…");
    clearTimeout(noMicTimer);
    noMicTimer = setTimeout(() => say(NO_MIC), NO_MIC_AFTER);
    engine.start({
      lang,
      onState: (state) => {
        clearTimeout(noMicTimer);
        say(state === "audio" ? "Micro ouvert : parlez." : "Je vous entends…");
      },
      onInterim: (text) => {
        if (text) clearTimeout(noMicTimer);
        interim.textContent = text;
      },
      onFinal: (text) => {
        clearTimeout(noMicTimer);
        insert(text);
      },
      onEnd: () => {
        clearTimeout(noMicTimer);
        listening(false);
        interim.textContent = "";
        if (!failed) say("");
        if (active === me) active = null;
      },
      onError: (message) => {
        failed = true;
        say(message, true);
        notify(message, "error");
      },
    });
  });

  return el("div", { class: "dictation-field" }, [textarea, button, status, interim]);
}

// Table des matières : tous les titres de la page, toujours dépliés.

import { $, el } from "./dom.js";
import { content } from "./shell.js";

function load(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(`wiki.${key}`)) ?? fallback;
  } catch {
    return fallback;
  }
}

function save(key, value) {
  try {
    localStorage.setItem(`wiki.${key}`, JSON.stringify(value));
  } catch {
    /* stockage indisponible : on garde l'état en mémoire */
  }
}

const outline = $("outline");
const outlineList = $("outline-list");
const outlineButton = $("outline-button");
let outlineHeadings = [];

export function renderOutline() {
  outlineHeadings = [...content.querySelectorAll(".block-heading")];
  outlineHeadings.forEach((heading, i) => (heading.id = `titre-${i + 1}`));
  const empty = outlineHeadings.length === 0;
  outline.hidden = empty;
  outlineButton.hidden = empty;
  setOutlineOpen(!outlineIsOverlay() && load("outline", false));
  const minLevel = Math.min(...outlineHeadings.map(levelOf));
  outlineList.replaceChildren(
    ...outlineHeadings.map((heading) =>
      el(
        "a",
        {
          href: `#${heading.id}`,
          style: `padding-left:${8 + (levelOf(heading) - minLevel) * 14}px`,
          title: heading.textContent,
          onclick: (event) => {
            event.preventDefault(); // le hash sert à la navigation entre pages
            heading.scrollIntoView({ behavior: "smooth", block: "start" });
            if (outlineIsOverlay()) setOutlineOpen(false);
          },
        },
        [heading.textContent],
      ),
    ),
  );
  highlightOutline();
}

function levelOf(heading) {
  return Number(heading.className.match(/level-(\d)/)[1]);
}

// Le titre actif est le dernier passé sous la barre du haut.
function highlightOutline() {
  let active = -1;
  outlineHeadings.forEach((heading, i) => {
    if (heading.getBoundingClientRect().top <= 80) active = i;
  });
  [...outlineList.children].forEach((link, i) => link.classList.toggle("active", i === active));
}

// Fermée par défaut. Sur grand écran, le choix est mémorisé dans ce navigateur.
function setOutlineOpen(open) {
  outline.classList.toggle("open", open);
  outlineButton.setAttribute("aria-expanded", String(open));
  if (open) highlightOutline();
}

function outlineIsOverlay() {
  return window.matchMedia("(max-width: 1100px)").matches;
}

let scrollPending = false;
window.addEventListener("scroll", () => {
  if (scrollPending) return;
  scrollPending = true;
  requestAnimationFrame(() => {
    scrollPending = false;
    highlightOutline();
  });
});
outlineButton.addEventListener("click", (event) => {
  event.stopPropagation();
  const open = !outline.classList.contains("open");
  setOutlineOpen(open);
  if (!outlineIsOverlay()) save("outline", open);
});

export function hideOutline() {
  outline.hidden = true;
  outlineButton.hidden = true;
}

// Sur petit écran, la table des matières recouvre la page : un clic ailleurs la ferme.
export function closeOutlineOverlay() {
  if (outlineIsOverlay()) setOutlineOpen(false);
}

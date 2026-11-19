// Affichage téléphone de la barre de la page : « ⋯ » ouvre les autres actions de la page, un toucher sur le titre
// montre le fil d'Ariane complet, la barre se cache quand on descend dans la page. Sur un grand écran, rien ne change
// (la mise en page est dans la feuille de style).

import { $ } from "./dom.js";
import { content, breadcrumb } from "./shell.js";
import { headerVisibility, STEP } from "./header-visibility.js";

const phone = matchMedia("(max-width: 760px)");

export function attachPhoneBar() {
  const bar = document.querySelector(".topbar");
  const actions = document.querySelector(".topbar-actions");
  const more = $("more-button");

  const setOpen = (open) => {
    actions.classList.toggle("open", open);
    more.setAttribute("aria-expanded", String(open));
  };
  more.addEventListener("click", (event) => {
    event.stopPropagation();
    setOpen(!actions.classList.contains("open"));
  });
  // Une action choisie ferme le menu, sauf déplacer et l'historique, qui ouvrent leur liste dans le menu.
  actions.addEventListener("click", (event) => {
    const chosen = event.target.closest("button, a");
    if (chosen && chosen !== more && !chosen.matches("#move-button, #history-button") && !event.target.closest(".move-picker, .history-list")) setOpen(false);
  });
  document.addEventListener("click", (event) => !event.target.closest(".topbar-actions") && setOpen(false));
  document.addEventListener("keydown", (event) => event.key === "Escape" && setOpen(false));

  $("add-property-button").addEventListener("click", () => content.querySelector(".property-add")?.click());

  breadcrumb.addEventListener("click", (event) => {
    if (phone.matches && event.target.closest(".crumb.current")) breadcrumb.classList.toggle("expanded");
  });

  let before = scrollY;
  let visible = true;
  addEventListener(
    "scroll",
    () => {
      const now = scrollY;
      visible = actions.classList.contains("open") || headerVisibility({ before, now, visible });
      bar.classList.toggle("tucked", phone.matches && !visible);
      if (Math.abs(now - before) > STEP) before = now; // des petits pas qui s'ajoutent finissent par compter

    },
    { passive: true },
  );
}

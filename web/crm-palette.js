// CRM : la palette des couleurs des projets, un bouton rond par couleur, celle choisie marquée. Sert à la couleur d'un
// projet (onglet Projets) et à celle d'une action (sa fenêtre), qui peut aussi n'en avoir aucune.

import { PROJECT_COLORS, projectColorLabel } from "./crm-colors.js";
import { el } from "./dom.js";

// label : le nom du groupe ; chosen : la couleur choisie (« » : aucune) ; pick(couleur) : la choisir ; withNone : un bouton
// « Sans couleur » en plus ; className : la mise en page de l'écran.
export function colorPalette({ label, chosen, pick, withNone = false, className = "" }) {
  const button = (color, name, style) => el("button", {
    type: "button", class: `crm-palette-color${color ? "" : " none"}`, style, "aria-label": name, title: name,
    "aria-pressed": String(color === chosen), onclick: () => pick(color),
  });
  return el("div", { class: `crm-palette ${className}`.trim(), role: "group", "aria-label": label }, [
    ...Object.entries(PROJECT_COLORS).map(([color, hue]) => button(color, projectColorLabel(color), `background: ${hue}`)),
    ...(withNone ? [button("", "Sans couleur", "")] : []),
  ]);
}

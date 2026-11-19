// Les 10 couleurs des projets du CRM : leurs teintes (le serveur ne connaît que leurs noms, dans le même ordre), et le
// texte, blanc ou presque noir, qu'on y lit. Les teintes sont assez
// éloignées pour ne pas se confondre, et le texte lisible sur chacune : verrouillé par tests/interface/crm-colors.test.mjs.

export const PROJECT_COLORS = {
  rouge: "#dc2626",
  orange: "#f97316",
  jaune: "#e3c400",
  vert: "#22a447",
  turquoise: "#14b8b0",
  bleu: "#2563eb",
  violet: "#9333ea",
  rose: "#ec6aa8",
  marron: "#92643a",
  ardoise: "#64748b",
};

// Le nom affiché d'une couleur (le serveur écrit « emeraude », sans accent).
export const COLOR_LABELS = { emeraude: "émeraude" };
export const projectColorLabel = (name) => COLOR_LABELS[name] ?? name;

const channel = (value) => ((value /= 255) <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);

function luminance(color) {
  const [r, g, b] = [1, 3, 5].map((i) => channel(parseInt(color.slice(i, i + 2), 16)));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

// Le contraste (1 à 21) entre deux couleurs #rrggbb, comme le calcule WCAG.
export function contrast(a, b) {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

const WHITE = "#ffffff";
const DARK = "#111827";

// Le texte lisible sur cette couleur : celui des deux qui a le meilleur contraste.
export const projectInk = (color) => (contrast(color, WHITE) >= contrast(color, DARK) ? WHITE : DARK);

// La couleur d'un projet d'après son nom : celle de la palette, ou ce gris si elle est inconnue.
export const DEFAULT_PROJECT_COLOR = "#9ca3af";
export const projectColor = (name) => PROJECT_COLORS[name] ?? DEFAULT_PROJECT_COLOR;

// Le style d'une étiquette ou d'une pastille de cette couleur de projet (gris si elle est inconnue).
export function projectStyle(name) {
  const color = projectColor(name);
  return `background: ${color}; color: ${projectInk(color)}`;
}

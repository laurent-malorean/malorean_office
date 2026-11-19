// Les 10 couleurs des projets du CRM : toutes distinctes, jamais confondues, et un texte lisible dessus.
import { test } from "node:test";
import assert from "node:assert/strict";
import { PROJECT_COLORS, contrast, projectInk } from "../../web/crm-colors.js";

const hex = (color) => [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));

// L'écart perceptuel (CIELAB, ΔE 1976) entre deux couleurs : au-dessus de 20, on les distingue sans peine.
function lab(color) {
  const lin = (c) => ((c /= 255) <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const [r, g, b] = hex(color).map(lin);
  const x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047;
  const y = r * 0.2126 + g * 0.7152 + b * 0.0722;
  const z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883;
  const f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  return [116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))];
}
const distance = (a, b) => Math.hypot(...lab(a).map((v, i) => v - lab(b)[i]));

test("la palette a 10 couleurs, toutes distinctes, chacune écrite en #rrggbb", () => {
  const colors = Object.values(PROJECT_COLORS);
  assert.equal(Object.keys(PROJECT_COLORS).length, 10);
  assert.equal(new Set(colors).size, 10);
  for (const color of colors) assert.match(color, /^#[0-9a-f]{6}$/);
});

test("deux couleurs de la palette ne se confondent jamais (écart perceptuel d'au moins 30)", () => {
  const entries = Object.entries(PROJECT_COLORS);
  for (let i = 0; i < entries.length; i++) {
    for (let j = i + 1; j < entries.length; j++) {
      assert.ok(distance(entries[i][1], entries[j][1]) >= 30, `${entries[i][0]} et ${entries[j][0]} se ressemblent trop`);
    }
  }
});

test("le texte d'une étiquette, blanc ou presque noir, est lisible sur chaque couleur (contraste d'au moins 4,5)", () => {
  for (const [name, color] of Object.entries(PROJECT_COLORS)) {
    assert.ok(contrast(color, projectInk(color)) >= 4.5, `${name} : texte illisible`);
  }
});

test("le texte est blanc sur une couleur sombre et foncé sur une couleur claire", () => {
  assert.equal(projectInk("#2563eb"), "#ffffff");
  assert.notEqual(projectInk("#e3c400"), "#ffffff");
});

test("la couleur d'un projet : celle de la palette, ou le gris des couleurs inconnues", async () => {
  const { projectColor, DEFAULT_PROJECT_COLOR } = await import("../../web/crm-colors.js");
  assert.equal(projectColor("rouge"), PROJECT_COLORS.rouge);
  assert.equal(projectColor("inconnue"), DEFAULT_PROJECT_COLOR);
  assert.equal(projectColor(undefined), DEFAULT_PROJECT_COLOR);
});

test("le nom affiché d'une couleur de projet : « emeraude » prend son accent", async () => {
  const { projectColorLabel } = await import("../../web/crm-colors.js");
  assert.equal(projectColorLabel("emeraude"), "émeraude");
  assert.equal(projectColorLabel("rouge"), "rouge");
});

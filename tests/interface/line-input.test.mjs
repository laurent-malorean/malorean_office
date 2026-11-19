// Saisie sur une ligne : Entrée valide le texte (non vide), Échap l'abandonne, le reste ne fait rien.
import test from "node:test";
import assert from "node:assert/strict";
import { lineKey } from "../../web/line-input.js";

test("Entrée valide le texte, sans les espaces autour", () => assert.deepEqual(lineKey("Enter", "  Préparer la démo "), { type: "enter", text: "Préparer la démo" }));
test("Entrée sur un champ vide ne valide rien", () => {
  assert.equal(lineKey("Enter", ""), null);
  assert.equal(lineKey("Enter", "   "), null);
});
test("Échap abandonne, même avec du texte", () => assert.deepEqual(lineKey("Escape", "x"), { type: "escape" }));
test("une autre touche ne fait rien", () => assert.equal(lineKey("a", "x"), null));

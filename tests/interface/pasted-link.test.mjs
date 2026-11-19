// Adresse collée dans un bloc : elle devient un lien cliquable.
import { test } from "node:test";
import assert from "node:assert/strict";
import { pastedLink } from "../../web/text-editing.js";

const at = (value, start = value.length, end = start) => ({ value, start, end });

test("une adresse collée seule devient un lien, le curseur après", () => {
  assert.deepEqual(pastedLink(at("Voir "), "https://exemple.fr/a?b=1"), at("Voir <https://exemple.fr/a?b=1>"));
  assert.deepEqual(pastedLink(at("Voir  ici", 5), " http://x.fr\n"), at("Voir <http://x.fr> ici", 18));
});

test("collée sur un texte sélectionné, ce texte devient le lien", () => {
  assert.deepEqual(pastedLink(at("Lire la doc vite", 8, 11), "https://doc.fr"), at("Lire la [doc](https://doc.fr) vite", 29));
});

test("ce qui n'est pas une adresse seule est collé tel quel", () => {
  for (const text of ["bonjour", "voir https://x.fr", "ftp://x.fr", "https://", "https://a.fr https://b.fr", "javascript:alert(1)"]) {
    assert.equal(pastedLink(at("a "), text), null, text);
  }
});

test("là où un lien s'écrit déjà, ou dans du code, l'adresse reste telle quelle", () => {
  assert.equal(pastedLink(at("[texte]("), "https://x.fr"), null);
  assert.equal(pastedLink(at("<"), "https://x.fr"), null);
  assert.equal(pastedLink(at("du `code "), "https://x.fr"), null);
  assert.equal(pastedLink(at("```\n"), "https://x.fr"), null);
});

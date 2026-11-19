// Liens dans un commentaire : les adresses internet deviennent cliquables, le reste s'affiche tel qu'écrit.
import { test } from "node:test";
import assert from "node:assert/strict";
import { commentParts } from "../../web/comment-links.js";

test("un commentaire sans adresse reste un seul texte", () => {
  assert.deepEqual(commentParts("Relancé par téléphone"), [{ text: "Relancé par téléphone" }]);
});

test("une adresse seule devient un lien, sans la ponctuation qui la suit", () => {
  assert.deepEqual(commentParts("Voir https://exemple.fr/a?b=1, puis http://x.fr."), [
    { text: "Voir " },
    { text: "https://exemple.fr/a?b=1", href: "https://exemple.fr/a?b=1" },
    { text: ", puis " },
    { text: "http://x.fr", href: "http://x.fr" },
    { text: "." },
  ]);
});

test("une adresse entre parenthèses garde ses propres parenthèses", () => {
  assert.deepEqual(commentParts("(https://fr.wikipedia.org/wiki/Lien_(web))"), [
    { text: "(" },
    { text: "https://fr.wikipedia.org/wiki/Lien_(web)", href: "https://fr.wikipedia.org/wiki/Lien_(web)" },
    { text: ")" },
  ]);
});

test("<adresse> et [texte](adresse) deviennent des liens", () => {
  assert.deepEqual(commentParts("Lire <https://doc.fr> et [la fiche](https://crm.fr/p) vite"), [
    { text: "Lire " },
    { text: "https://doc.fr", href: "https://doc.fr" },
    { text: " et " },
    { text: "la fiche", href: "https://crm.fr/p" },
    { text: " vite" },
  ]);
});

test("ce qui n'est pas une adresse http ou https reste du texte", () => {
  for (const text of ["javascript:alert(1)", "[x](javascript:alert(1))", "ftp://x.fr", "https://"]) {
    assert.ok(commentParts(text).every((part) => !part.href), text);
  }
});

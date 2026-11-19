// Barre de la page sur téléphone : cachée quand on descend dans la page, revenue quand on remonte.
import { test } from "node:test";
import assert from "node:assert/strict";
import { headerVisibility } from "../../web/header-visibility.js";

test("en haut de la page, la barre est toujours visible", () => {
  assert.equal(headerVisibility({ before: 30, now: 50, visible: true }), true);
  assert.equal(headerVisibility({ before: 400, now: 20, visible: false }), true);
});

test("on descend : la barre se cache ; on remonte : elle revient", () => {
  assert.equal(headerVisibility({ before: 300, now: 340, visible: true }), false);
  assert.equal(headerVisibility({ before: 340, now: 300, visible: false }), true);
});

test("un petit mouvement ne change rien", () => {
  assert.equal(headerVisibility({ before: 300, now: 304, visible: true }), true);
  assert.equal(headerVisibility({ before: 304, now: 300, visible: false }), false);
});

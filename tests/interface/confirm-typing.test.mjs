// La confirmation par saisie : le mot demandé est accepté sans tenir compte de la casse ni des espaces autour.
import { test } from "node:test";
import assert from "node:assert/strict";
import { typedWord } from "../../web/confirm-typing.js";

test("le mot exact est accepté", () => assert.equal(typedWord("OUI", "OUI"), true));
test("la casse et les espaces autour sont ignorés", () => assert.equal(typedWord("  oui ", "OUI"), true));
test("une saisie vide est refusée", () => assert.equal(typedWord("", "OUI"), false));
test("un autre mot est refusé", () => assert.equal(typedWord("ouiii", "OUI"), false));
test("« non » est refusé", () => assert.equal(typedWord("non", "OUI"), false));

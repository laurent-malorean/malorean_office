// Chercher sans compter les majuscules ni les accents.
import test from "node:test";
import assert from "node:assert/strict";
import { plain } from "../../web/text-search.js";

test("ni majuscules ni accents", () => assert.equal(plain("Éléphant À Noël"), "elephant a noel"));
test("les espaces sont gardés : « foo bar » se cherche en entier", () => assert.equal(plain("Foo "), "foo "));

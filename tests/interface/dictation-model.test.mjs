// Dictée : où et comment le texte dicté s'insère dans un champ, sans navigateur.
import { test } from "node:test";
import assert from "node:assert/strict";
import { insertDictated } from "../../web/dictation-model.js";

// insertDictated(valeur, début, fin, texte) → { value, caret } : le texte remplace la sélection [début, fin].

test("dans un champ vide, le texte prend une majuscule et le curseur va à sa fin", () => {
  assert.deepEqual(insertDictated("", 0, 0, "bonjour à tous"), { value: "Bonjour à tous", caret: 14 });
});

test("après un mot, une espace est ajoutée et la casse du texte est gardée", () => {
  assert.deepEqual(insertDictated("Bonjour", 7, 7, "je voudrais"), { value: "Bonjour je voudrais", caret: 19 });
});

test("après une fin de phrase, le texte prend une majuscule", () => {
  assert.equal(insertDictated("C'est fini.", 11, 11, "autre sujet").value, "C'est fini. Autre sujet");
  assert.equal(insertDictated("Vraiment ?", 10, 10, "oui").value, "Vraiment ? Oui");
  assert.equal(insertDictated("Super !", 7, 7, "merci").value, "Super ! Merci");
});

test("après une virgule, la casse est gardée", () => {
  assert.equal(insertDictated("Bonjour,", 8, 8, "je suis là").value, "Bonjour, je suis là");
});

test("après un retour à la ligne, le texte prend une majuscule et n'ajoute pas d'espace", () => {
  assert.equal(insertDictated("Un\n", 3, 3, "deux").value, "Un\nDeux");
});

test("au début d'un champ qui a déjà du texte, pas de majuscule forcée", () => {
  assert.deepEqual(insertDictated("suite du texte", 0, 0, "début"), { value: "début suite du texte", caret: 6 });
});

test("la sélection est remplacée", () => {
  assert.equal(insertDictated("Bonjour le monde entier", 8, 16, "tout le").value, "Bonjour tout le entier");
});

test("au milieu d'un texte, une espace de chaque côté seulement si besoin", () => {
  assert.equal(insertDictated("ab cd", 2, 2, "xx").value, "ab xx cd");
  assert.equal(insertDictated("abcd", 2, 2, "xx").value, "ab xx cd");
});

test("un texte qui commence par une ponctuation se colle au mot précédent", () => {
  assert.equal(insertDictated("Bonjour", 7, 7, ", merci").value, "Bonjour, merci");
  assert.equal(insertDictated("Bonjour", 7, 7, ".").value, "Bonjour.");
});

test("après une parenthèse ou un guillemet ouvrant, pas d'espace", () => {
  assert.equal(insertDictated("(", 1, 1, "voir plus loin").value, "(voir plus loin");
  assert.equal(insertDictated("« ", 2, 2, "bonjour").value, "« Bonjour");
});

test("les espaces autour du texte dicté sont retirées", () => {
  assert.equal(insertDictated("Bonjour", 7, 7, "  merci  ").value, "Bonjour merci");
});

test("un texte vide ne change rien", () => {
  assert.deepEqual(insertDictated("Bonjour", 3, 3, "   "), { value: "Bonjour", caret: 3 });
});

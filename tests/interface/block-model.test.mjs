// Éditeur de blocs : les règles de la saisie, sans écran.
import { test } from "node:test";
import assert from "node:assert/strict";
import * as blocks from "../../web/block-model.js";
import { config } from "../../web/config.js";

// Les types de callout, comme les donne le serveur (/api/config).
config.calloutKinds = ["note", "abstract", "info", "todo", "tip", "success", "question", "warning", "failure", "danger", "bug", "example", "quote"];

test("le menu « / » trouve les commandes par leur nom ou leurs mots-clés, sans accents ni majuscules", () => {
  assert.deepEqual(blocks.slashQuery("/tit"), "tit");
  assert.equal(blocks.slashQuery("texte /tit"), null);
  assert.deepEqual(blocks.matchingCommands("titre 2").map((c) => c.label), ["Titre 2"]);
  assert.deepEqual(blocks.matchingCommands("carte").map((c) => c.label), ["MindMapping"]);
  assert.ok(blocks.matchingCommands("ECHEC").some((c) => c.label === "Callout Échec"));
});

test("« [[ » ou « @ » en début de mot ouvrent le choix d'une page ; pas une adresse électronique", () => {
  assert.deepEqual(blocks.linkQuery("Voir [[rout"), { start: 5, text: "[[rout", query: "rout" });
  assert.deepEqual(blocks.linkQuery("@arch"), { start: 0, text: "@arch", query: "arch" });
  assert.equal(blocks.linkQuery("contact@example"), null);
});

test("« /page Titre » crée une page", () => {
  assert.equal(blocks.pageCommand(" /page Mon plan "), "Mon plan");
  assert.equal(blocks.pageCommand("/pages"), null);
});

test("Entrée continue une liste avec le même marqueur (case décochée, numéro 1) ; sur un élément vide, on en sort", () => {
  assert.equal(blocks.continuation("- [x] fait"), "- [ ] ");
  assert.equal(blocks.continuation("  3. trois"), "  1. ");
  assert.equal(blocks.continuation("Un paragraphe"), "");
  assert.ok(blocks.isEmptyListItem("- [ ] "));
  assert.ok(!blocks.isEmptyListItem("- a"));
});

test("Tab sur la première ligne : la puce rejoint, en sous-élément, la puce du bloc précédent", () => {
  assert.equal(blocks.underPrevious("- a", "- b\n  - c"), "- a\n  - b\n    - c");
  assert.equal(blocks.underPrevious("Un paragraphe", "- b"), null);
  assert.equal(blocks.underPrevious(undefined, "- b"), null);
});

test("une case cochée ou décochée dans son Markdown", () => {
  assert.equal(blocks.toggleCheckbox("- [ ] Slides", true), "- [x] Slides");
  assert.equal(blocks.toggleCheckbox("  * [X] Micro", false), "  * [ ] Micro");
});

test("le contenu à enregistrer : un « / » seul ne crée rien ; une ligne vide s'ouvre vide", () => {
  assert.equal(blocks.toSave(" / "), "");
  assert.equal(blocks.shownFor(blocks.EMPTY_LINE), "");
  assert.ok(blocks.isCode("```\nx") && blocks.isCode("    x") && !blocks.isCode("x"));
});

test("un tableau de texte (en-tête, ligne de tirets) garde ses lignes : Entrée y ajoute une ligne, comme dans un bloc de code", () => {
  assert.ok(blocks.isTable("| A | B |\n|---|---|"));
  assert.ok(blocks.isTable("A | B\n:---:|---:\n1 | 2"));
  assert.ok(!blocks.isTable("| A | B |"));
  assert.ok(!blocks.isTable("un paragraphe\n---"));
  assert.ok(!blocks.isTable("| A |\n| 1 |"));
});

test("glisser un bloc : le déplacement d'après la place où il est lâché", () => {
  assert.equal(blocks.dropOffset(1, 4), 2); // lâché avant le bloc 4 : il passe après le bloc 3
  assert.equal(blocks.dropOffset(3, 0), -3);
  assert.equal(blocks.dropOffset(2, 3), 0); // juste après lui-même : rien ne change
});

test("après un enregistrement, le bloc suivant d'après le nombre de blocs que le bloc saisi a produits", () => {
  assert.equal(blocks.nextPosition(2, false, 5, 6), 4); // un bloc devenu deux
  assert.equal(blocks.nextPosition(2, true, 5, 6), 3); // un bloc inséré
  assert.equal(blocks.nextPosition(2, false, 5, 4), 2); // un bloc supprimé
});

test("les types de callout du menu sont ceux du serveur ; un type sans libellé ici garde son nom", () => {
  const saved = config.calloutKinds;
  config.calloutKinds = ["note", "nouveau"];
  assert.deepEqual(blocks.slashCommands().filter((c) => c.label.startsWith("Callout")).map((c) => c.label), ["Callout Note", "Callout nouveau"]);
  config.calloutKinds = saved;
});

test("« /task_monthly » propose le planning mensuel, qui crée une page", () => {
  const [command] = blocks.matchingCommands("task_monthly");
  assert.equal(command.label, "Planning mensuel");
  assert.equal(command.page, "monthly");
});

test("le mois proposé par défaut est le mois à venir", () => {
  assert.equal(blocks.nextMonth(new Date(2026, 9, 30)), "2026-11");
  assert.equal(blocks.nextMonth(new Date(2026, 11, 15)), "2027-01");
});

test("une case vide s'ouvre avec une espace après le crochet, pour écrire à sa suite", () => {
  assert.equal(blocks.shownFor("- [ ]"), "- [ ] ");
  assert.equal(blocks.shownFor("- [x]"), "- [x] ");
  assert.equal(blocks.shownFor("- [ ] déjà écrit"), "- [ ] déjà écrit");
  assert.equal(blocks.shownFor("&nbsp;"), "");
});

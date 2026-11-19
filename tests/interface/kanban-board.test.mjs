// Le modèle d'une action du CRM : ses tags, ses checklists et ses commentaires.
import { test } from "node:test";
import assert from "node:assert/strict";
import * as kanban from "../../web/kanban-board.js";

test("checklists : ajouter, renommer, éléments cochés, avancement de la carte", () => {
  const card = { title: "c", description: "", checklists: [], comments: [], color: "" };
  kanban.addChecklist(card, "Préparation");
  kanban.addItem(card, 0, "Slides");
  kanban.addItem(card, 0, "Répétition");
  kanban.setDone(card, 0, 0, true);
  kanban.renameChecklist(card, 0, "Avant");
  kanban.addChecklist(card, "Matériel");
  kanban.addItem(card, 1, "Micro");
  assert.deepEqual(kanban.progress(card.checklists[0]), { done: 1, total: 2, percent: 50 });
  assert.deepEqual(kanban.cardProgress(card), { done: 1, total: 3 });
  kanban.deleteItem(card, 0, 1);
  kanban.deleteChecklist(card, 1);
  assert.deepEqual(card.checklists, [{ name: "Avant", items: [{ text: "Slides", done: true }] }]);
});

test("commentaires : ajouter, modifier, supprimer ; un texte vide ne change rien", () => {
  const card = { title: "c", description: "", checklists: [], comments: [], color: "" };
  assert.equal(kanban.addComment(card, "laurent", "2026-10-24 10:12", "  "), false);
  kanban.addComment(card, "laurent", "2026-10-24 10:12", " Penser au micro ");
  assert.equal(kanban.editComment(card, 0, " "), false);
  kanban.editComment(card, 0, "Penser au câble");
  assert.deepEqual(card.comments, [{ author: "laurent", date: "2026-10-24 10:12", text: "Penser au câble" }]);
  kanban.deleteComment(card, 0);
  assert.deepEqual(card.comments, []);
});

test("tags : ajouter (sans doublon ni virgule), retirer, ceux de plusieurs actions, une couleur stable", () => {
  const card = { title: "a" };
  const other = { title: "d" };
  assert.equal(kanban.addTag(card, " Urgent "), true);
  assert.equal(kanban.addTag(card, "urgent"), false); // déjà là, sans compter la casse
  assert.equal(kanban.addTag(card, "  "), false);
  assert.equal(kanban.addTag(card, "a,b"), false); // la virgule sépare les tags dans le fichier
  assert.deepEqual(card.tags, ["Urgent"]);
  kanban.addTag(other, "Site mobile");
  kanban.addTag(other, "urgent");
  assert.deepEqual(kanban.tagsOf([card, other]), ["Site mobile", "Urgent"]); // sans doublon, par ordre alphabétique
  kanban.removeTag(card, "URGENT");
  assert.deepEqual(card.tags, []);
  const colors = ["rouge", "orange", "jaune"];
  assert.equal(kanban.tagColor("Urgent", colors), kanban.tagColor("urgent", colors)); // la même, quelle que soit la casse
  assert.ok(colors.includes(kanban.tagColor("Urgent", colors)));
});

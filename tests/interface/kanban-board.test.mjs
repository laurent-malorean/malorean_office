// Kanban : déplacer une carte ou une colonne (glisser-déposer).
import { test } from "node:test";
import assert from "node:assert/strict";
import { moveCard, moveColumn } from "../../web/kanban-board.js";

const board = () => [
  { title: "À faire", cards: [{ title: "a" }, { title: "b" }, { title: "c" }] },
  { title: "Fait", cards: [{ title: "d" }] },
];
const titles = (columns) => columns.map((c) => [c.title, c.cards.map((card) => card.title)]);

test("une carte va dans une autre colonne, à l'endroit lâché", () => {
  const columns = board();
  assert.equal(moveCard(columns, { column: 0, index: 1 }, 1, 0), true);
  assert.deepEqual(titles(columns), [["À faire", ["a", "c"]], ["Fait", ["b", "d"]]]);
});

test("une carte descend dans sa colonne : sa place compte comme déjà libérée", () => {
  const columns = board();
  moveCard(columns, { column: 0, index: 0 }, 0, 3);
  assert.deepEqual(titles(columns)[0], ["À faire", ["b", "c", "a"]]);
});

test("une carte lâchée à sa place ne change rien", () => {
  const columns = board();
  assert.equal(moveCard(columns, { column: 0, index: 1 }, 0, 2), false);
  assert.deepEqual(titles(columns), titles(board()));
});

test("une colonne change de place ; lâchée à sa place, rien ne change", () => {
  const columns = board();
  assert.equal(moveColumn(columns, 1, 1), false);
  assert.equal(moveColumn(columns, 0, 2), true);
  assert.deepEqual(columns.map((c) => c.title), ["Fait", "À faire"]);
});

// --- Les autres opérations du tableau ---
import * as kanban from "../../web/kanban-board.js";

test("colonnes : ajouter, renommer (seulement si le titre change), supprimer", () => {
  const columns = board();
  kanban.addColumn(columns, "En revue");
  assert.equal(kanban.renameColumn(columns, 2, " En revue "), false);
  assert.equal(kanban.renameColumn(columns, 2, "Revue"), true);
  kanban.deleteColumn(columns, 0);
  assert.deepEqual(columns.map((c) => c.title), ["Fait", "Revue"]);
});

test("cartes : ajouter (vide), renommer, colorer, décrire, supprimer", () => {
  const columns = board();
  kanban.addCard(columns, 1, "e");
  const card = columns[1].cards[1];
  assert.deepEqual(card, { title: "e", description: "", checklists: [], comments: [], color: "", due: "", tags: [] });
  assert.equal(kanban.renameCard(card, "e"), false);
  assert.equal(kanban.renameCard(card, " Étape "), true);
  kanban.setColor(card, "rouge");
  kanban.setDescription(card, "  Pour **lundi**. \n");
  assert.deepEqual([card.title, card.color, card.description], ["Étape", "rouge", "Pour **lundi**."]);
  kanban.deleteCard(columns, 1, 1);
  assert.deepEqual(titles(columns)[1], ["Fait", ["d"]]);
});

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

test("échéance : un jour ou rien ; la pastille d'une carte ne vaut pas pour la dernière colonne", () => {
  const columns = board();
  const card = columns[0].cards[0];
  assert.equal(kanban.setDue(card, "2026-11-10"), true);
  assert.equal(card.due, "2026-11-10");
  assert.equal(kanban.setDue(card, "demain"), false); // pas un jour : refusée, l'échéance reste
  assert.equal(card.due, "2026-11-10");
  assert.deepEqual(kanban.cardDue(columns, 0, card, "2026-11-12"), { kind: "late", text: "En retard de 2 jours" });
  assert.deepEqual(kanban.cardDue(columns, columns.length - 1, card, "2026-11-12"), { kind: "later", text: "2026-11-10" }); // faite : plus de retard
  assert.equal(kanban.setDue(card, ""), true);
  assert.equal(kanban.cardDue(columns, 0, card, "2026-11-12"), null);
});

test("recherche : un mot du titre ou de la description, sans compter majuscules ni accents", () => {
  const card = { title: "Préparer la démo", description: "Pour **lundi**, chez Éléonore." };
  assert.equal(kanban.cardMatches(card, ""), true);
  assert.equal(kanban.cardMatches(card, "   "), true);
  assert.equal(kanban.cardMatches(card, "PREPARER"), true);
  assert.equal(kanban.cardMatches(card, "eleonore"), true);
  assert.equal(kanban.cardMatches(card, "lundi"), true);
  assert.equal(kanban.cardMatches(card, "contrat"), false);
});

test("tags : ajouter (sans doublon ni virgule), retirer, ceux du tableau, une couleur stable", () => {
  const columns = board();
  const card = columns[0].cards[0];
  assert.equal(kanban.addTag(card, " Urgent "), true);
  assert.equal(kanban.addTag(card, "urgent"), false); // déjà là, sans compter la casse
  assert.equal(kanban.addTag(card, "  "), false);
  assert.equal(kanban.addTag(card, "a,b"), false); // la virgule sépare les tags dans le fichier
  assert.deepEqual(card.tags, ["Urgent"]);
  kanban.addTag(columns[1].cards[0], "Site mobile");
  kanban.addTag(columns[1].cards[0], "urgent");
  assert.deepEqual(kanban.boardTags(columns), ["Site mobile", "Urgent"]); // sans doublon, par ordre alphabétique
  kanban.removeTag(card, "URGENT");
  assert.deepEqual(card.tags, []);
  const colors = ["rouge", "orange", "jaune"];
  assert.equal(kanban.tagColor("Urgent", colors), kanban.tagColor("urgent", colors)); // la même, quelle que soit la casse
  assert.ok(colors.includes(kanban.tagColor("Urgent", colors)));
});

test("filtre par tags : au moins un des tags cochés, ajouté à la recherche ; un tag qui n'existe plus est décoché", () => {
  const card = { title: "Livrer", description: "", tags: ["Urgent", "Client"] };
  assert.equal(kanban.cardMatches(card, "", new Set()), true);
  assert.equal(kanban.cardMatches(card, "", new Set(["urgent"])), true);
  assert.equal(kanban.cardMatches(card, "", new Set(["Site mobile", "Client"])), true);
  assert.equal(kanban.cardMatches(card, "", new Set(["Site mobile"])), false);
  assert.equal(kanban.cardMatches(card, "contrat", new Set(["Urgent"])), false); // les deux filtres s'ajoutent
  assert.equal(kanban.cardMatches({ title: "Sans tag" }, "", new Set(["Urgent"])), false);
  const columns = [{ title: "A", cards: [card] }];
  assert.deepEqual([...kanban.keptTags(new Set(["Urgent", "Fantôme"]), columns)], ["Urgent"]);
});

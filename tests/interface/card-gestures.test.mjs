// Les gestes sur les checklists et les commentaires d'une carte de Kanban ou d'une action du CRM : chacun change la carte,
// puis la fait enregistrer ou redessiner.
import test from "node:test";
import assert from "node:assert/strict";
import { cardGestures } from "../../web/card-gestures.js";

function setup() {
  const card = { title: "c", description: "", checklists: [], comments: [] };
  const log = { applied: [], editing: [] };
  const apply = (change, options) => {
    const kept = change() !== false; // un changement refusé (false) n'est pas enregistré
    log.applied.push({ kept, options });
  };
  const gestures = cardGestures({ target: () => card, apply, setEditing: (what) => log.editing.push(what), login: () => "laurent" });
  return { card, log, gestures };
}

test("ajouter une checklist puis un élément, cocher, retirer : la carte change à chaque geste", () => {
  const { card, gestures } = setup();
  gestures.addChecklist("Préparation");
  gestures.addItem(0, "Slides");
  gestures.setDone(0, 0, true);
  assert.deepEqual(card.checklists, [{ name: "Préparation", items: [{ text: "Slides", done: true }] }]);
  gestures.deleteItem(0, 0);
  gestures.renameChecklist(0, "Matériel");
  assert.deepEqual(card.checklists, [{ name: "Matériel", items: [] }]);
  gestures.deleteChecklist(0);
  assert.deepEqual(card.checklists, []);
});

test("ajouter ou renommer une checklist ferme la saisie, ajouter un élément la laisse ouverte pour le suivant", () => {
  const { gestures, log } = setup();
  gestures.addChecklist("A");
  assert.deepEqual(log.editing, [null]);
  gestures.addItem(0, "x");
  assert.deepEqual(log.editing, [null]);
});

test("un commentaire est signé de la personne connectée, daté, et la carte est relue ensuite (le wiki le signe lui-même)", () => {
  const { card, gestures, log } = setup();
  gestures.comment("Penser au micro");
  assert.equal(card.comments.length, 1);
  assert.equal(card.comments[0].author, "laurent");
  assert.match(card.comments[0].date, /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/);
  assert.deepEqual(log.applied[0].options, { reload: true });
});

test("un commentaire vide n'est ni ajouté ni enregistré, une modification vide non plus", () => {
  const { card, gestures, log } = setup();
  gestures.comment("   ");
  assert.deepEqual(card.comments, []);
  assert.equal(log.applied[0].kept, false);
  gestures.comment("Un");
  gestures.editComment(0, "  ");
  assert.equal(card.comments[0].text, "Un");
  assert.equal(log.applied[2].kept, false);
  assert.deepEqual(log.editing, []); // la saisie reste ouverte
  gestures.editComment(0, "Deux");
  assert.equal(card.comments[0].text, "Deux");
  assert.deepEqual(log.editing, [null]);
  gestures.deleteComment(0);
  assert.deepEqual(card.comments, []);
});

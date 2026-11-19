// La file des enregistrements d'un tableau Kanban : chaque geste part à son tour ; un geste qui n'a pas pu partir (pas de
// réponse) reste en tête et repart avec le geste suivant ; un geste refusé par le serveur vide la file et fait relire le tableau.
import { test } from "node:test";
import assert from "node:assert/strict";
import { pendingSaves } from "../../web/pending-saves.js";

function saves() {
  const s = { sent: [], kept: [], refused: [], saved: 0, cut: false };
  s.queue = pendingSaves({
    kept: (error) => s.kept.push(error.message),
    refused: (error) => s.refused.push(error.message),
    saved: () => (s.saved += 1),
  });
  s.op = (name, status) => async () => {
    if (s.cut) throw new TypeError("Failed to fetch");
    if (status) throw Object.assign(new Error(name), { status });
    s.sent.push(name);
  };
  return s;
}

test("les gestes partent un à un, dans l'ordre, puis le tableau est dit enregistré", async () => {
  const s = saves();
  s.queue.run(s.op("a"));
  await s.queue.run(s.op("b"));
  assert.deepEqual(s.sent, ["a", "b"]);
  assert.equal(s.queue.pending, false);
  assert.ok(s.saved >= 1);
});

test("un geste qui n'a pas pu partir repart avec le suivant, avant lui", async () => {
  const s = saves();
  s.cut = true;
  await s.queue.run(s.op("a"));
  assert.deepEqual(s.kept, ["Failed to fetch"]);
  assert.equal(s.queue.pending, true);

  s.cut = false;
  await s.queue.run(s.op("b"));
  assert.deepEqual(s.sent, ["a", "b"]);
  assert.equal(s.queue.pending, false);
});

test("un geste refusé par le serveur vide la file : ce qui suivait reposait sur un état périmé", async () => {
  const s = saves();
  s.queue.run(s.op("a", 409));
  await s.queue.run(s.op("b"));
  assert.deepEqual(s.refused, ["a"]);
  assert.deepEqual(s.sent, []);
  assert.equal(s.queue.pending, false);
});

test("un changement compté pendant une relecture la rend périmée", async () => {
  const s = saves();
  const asked = s.queue.changes;
  await s.queue.run(s.op("a"));
  assert.notEqual(s.queue.changes, asked);
});

test("quand l'écran apprend que tout est enregistré, la file n'est plus en cours", async () => {
  let pendingWhenTold = null;
  const queue = pendingSaves({ kept() {}, refused() {}, saved: () => (pendingWhenTold = queue.pending) });
  await queue.run(async () => {});
  assert.equal(pendingWhenTold, false);
});

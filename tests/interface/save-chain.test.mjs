// Enregistrer à chaque geste : un enregistrement à la fois, dans l'ordre, et rien d'envoyé si rien n'a changé.
import test from "node:test";
import assert from "node:assert/strict";
import { saveChain } from "../../web/save-chain.js";

// Un enregistrement qu'on termine à la main : sent garde les corps envoyés, finish(ok) termine le plus ancien en cours.
function fakeSave() {
  const sent = [];
  const pending = [];
  const save = (body) => (sent.push(body), new Promise((resolve) => pending.push(resolve)));
  const tick = () => new Promise((r) => setTimeout(r, 0));
  return { save, sent, finish: async (ok = true) => (await tick(), pending.shift()(ok), await tick()) };
}

test("un corps inchangé n'est pas renvoyé", async () => {
  const s = fakeSave();
  const commit = saveChain(s.save, { title: "A" });
  commit({ title: "A" });
  assert.deepEqual(s.sent, []);
  commit({ title: "B" });
  await s.finish();
  commit({ title: "B" });
  assert.deepEqual(s.sent, [{ title: "B" }]);
});

test("un geste fait pendant un enregistrement attend la fin du précédent", async () => {
  const s = fakeSave();
  const commit = saveChain(s.save, { title: "A" });
  commit({ title: "B" });
  commit({ title: "C" });
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(s.sent, [{ title: "B" }]); // le second attend : il partirait avec une version périmée
  await s.finish();
  assert.deepEqual(s.sent, [{ title: "B" }, { title: "C" }]);
});

test("un enregistrement refusé se retente au geste suivant, même identique", async () => {
  const s = fakeSave();
  const commit = saveChain(s.save, { title: "A" });
  commit({ title: "B" });
  await s.finish(false);
  commit({ title: "B" });
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(s.sent, [{ title: "B" }, { title: "B" }]);
});

test("commit rend la fin de l'enregistrement, pour attendre avant de fermer", async () => {
  const s = fakeSave();
  const commit = saveChain(s.save, { title: "A" });
  let done = false;
  commit({ title: "B" }).then(() => (done = true));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(done, false);
  await s.finish();
  assert.equal(done, true);
});

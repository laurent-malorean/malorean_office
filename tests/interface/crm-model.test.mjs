// CRM : les règles de l'écran, sans navigateur (date du jour, statut de départ, actions en cours et terminées, retard,
// recherche d'une personne).
import { test } from "node:test";
import assert from "node:assert/strict";
import { actionLine, filterPeople, initialStatus, isLate, splitActions, today } from "../../web/crm-model.js";

test("la date du jour au format 2026-10-26", () => {
  assert.equal(today(new Date(2026, 9, 6, 23, 59)), "2026-10-06");
});

test("une action IN naît en TODO ; une action OUT au statut choisi, Done par défaut", () => {
  assert.equal(initialStatus("IN", "Done"), "TODO");
  assert.equal(initialStatus("OUT"), "Done");
  assert.equal(initialStatus("OUT", "WaitingFor"), "WaitingFor");
});

test("une ligne d'action : date · sens · statut · titre", () => {
  assert.equal(actionLine({ date: "2026-10-26", direction: "IN", status: "TODO", title: "Devis" }), "2026-10-26 · IN · TODO · Devis");
});

test("les actions en cours d'un côté, les terminées de l'autre, chacune avec sa place", () => {
  const actions = [{ status: "TODO" }, { status: "WaitingFor" }, { status: "Done" }, { status: "Cancel" }];
  const { open, closed } = splitActions(actions);
  assert.deepEqual(open.map((a) => [a.index, a.status]), [[0, "TODO"], [1, "WaitingFor"]]);
  assert.deepEqual(closed.map((a) => [a.index, a.status]), [[2, "Done"], [3, "Cancel"]]);
});

test("une action en cours dont la date est passée est en retard ; une terminée, jamais", () => {
  assert.equal(isLate({ status: "TODO", date: "2026-10-25" }, "2026-10-26"), true);
  assert.equal(isLate({ status: "Progress", date: "2026-10-26" }, "2026-10-26"), false);
  assert.equal(isLate({ status: "Done", date: "2026-10-01" }, "2026-10-26"), false);
});

test("une personne se trouve par son nom, sans compter majuscules ni accents", () => {
  const people = [{ title: "Jean Dupont" }, { title: "Hélène Martin" }];
  assert.deepEqual(filterPeople(people, "helene").map((p) => p.title), ["Hélène Martin"]);
  assert.deepEqual(filterPeople(people, "  ").map((p) => p.title), ["Jean Dupont", "Hélène Martin"]);
  assert.deepEqual(filterPeople(people, "DUP").map((p) => p.title), ["Jean Dupont"]);
});

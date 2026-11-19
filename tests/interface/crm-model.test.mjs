// CRM : les règles de l'écran, sans navigateur (date du jour, statut de départ, actions en cours et terminées, retard,
// recherche d'une personne, colonnes du Kanban des actions).
import { test } from "node:test";
import assert from "node:assert/strict";
import { actionLine, actionsOf, boardColumns, filterPeople, initialStatus, isLate, openCount, openLabel, splitActions, today } from "../../web/crm-model.js";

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

test("les actions en cours d'un côté, les terminées de l'autre", () => {
  const actions = [{ status: "TODO" }, { status: "WaitingFor" }, { status: "Done" }, { status: "Cancel" }];
  const { open, closed } = splitActions(actions);
  assert.deepEqual(open.map((a) => a.status), ["TODO", "WaitingFor"]);
  assert.deepEqual(closed.map((a) => a.status), ["Done", "Cancel"]);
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

test("le Kanban des actions : une colonne par statut, chacune de la plus ancienne à la plus récente", () => {
  const actions = [
    { title: "b", status: "TODO", date: "2026-10-20" },
    { title: "a", status: "TODO", date: "2026-10-02" },
    { title: "c", status: "WaitingFor", date: "2026-10-25" },
  ];
  const columns = boardColumns(actions, "2026-10-26");
  assert.deepEqual(columns.map((c) => [c.status, c.cards.map((a) => a.title)]), [
    ["TODO", ["a", "b"]], ["Progress", []], ["WaitingFor", ["c"]], ["Done", []], ["Cancel", []],
  ]);
});

test("Done et Cancel ne montrent que les 30 derniers jours ; une action en cours, toujours", () => {
  const actions = [
    { title: "vieille", status: "Done", date: "2026-09-25" },
    { title: "limite", status: "Done", date: "2026-09-26" },
    { title: "annulée", status: "Cancel", date: "2026-01-01" },
    { title: "oubliée", status: "TODO", date: "2025-01-01" },
  ];
  const columns = Object.fromEntries(boardColumns(actions, "2026-10-26").map((c) => [c.status, c.cards.map((a) => a.title)]));
  assert.deepEqual(columns.Done, ["limite"]);
  assert.deepEqual(columns.Cancel, []);
  assert.deepEqual(columns.TODO, ["oubliée"]);
});

test("le nombre d'actions en cours, en tout ou d'une personne, et son libellé", () => {
  const actions = [
    { status: "TODO", person: { id: "p/jean" } },
    { status: "WaitingFor", person: { id: "p/jean" } },
    { status: "Done", person: { id: "p/jean" } },
    { status: "Progress", person: { id: "p/marie" } },
  ];
  assert.equal(openCount(actions), 3);
  assert.deepEqual(actionsOf(actions, "p/jean").map((a) => a.status), ["TODO", "WaitingFor", "Done"]);
  assert.equal(openCount(actionsOf(actions, "p/jean")), 2);
  assert.deepEqual([0, 1, 2].map(openLabel), ["Aucune action en cours", "1 action en cours", "2 actions en cours"]);
});

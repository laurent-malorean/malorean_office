// CRM : les règles de l'écran, sans navigateur (date du jour, statut de départ, actions en cours et terminées, retard,
// recherche d'une personne, colonnes du Kanban des actions).
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  actionLine, actionsOf, boardColumns, filterPeople, initialStatus, isDueToday, isLate, lateCount, lateDays, lateLabel, openCount, openLabel,
  splitActions, today,
} from "../../web/crm-model.js";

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
  assert.deepEqual([0, 1, 2].map((n) => openLabel(n)), ["Aucune action en cours", "1 action en cours", "2 actions en cours"]);
});

test("le retard commence le jour qui suit la date, et se compte en jours", () => {
  const todo = { status: "TODO", date: "2026-10-26" };
  assert.equal(lateDays(todo, "2026-10-25"), 0); // à venir
  assert.equal(lateDays(todo, "2026-10-26"), 0); // le jour même : pas encore en retard
  assert.equal(lateDays(todo, "2026-10-27"), 1);
  assert.equal(lateDays(todo, "2026-10-29"), 3);
});

test("les jours de retard sont des jours calendaires, malgré un changement de mois ou d'heure", () => {
  assert.equal(lateDays({ status: "Progress", date: "2026-10-30" }, "2026-11-02"), 3);
  assert.equal(lateDays({ status: "WaitingFor", date: "2026-10-24" }, "2026-10-27"), 3); // le changement d'heure est le 25
  assert.equal(lateDays({ status: "TODO", date: "2025-12-30" }, "2026-01-02"), 3);
});

test("une action faite ou annulée n'est jamais en retard, même très ancienne", () => {
  for (const status of ["Done", "Cancel"]) {
    assert.equal(lateDays({ status, date: "2020-01-01" }, "2026-10-27"), 0);
    assert.equal(isLate({ status, date: "2020-01-01" }, "2026-10-27"), false);
  }
});

test("une action est en retard quand elle a au moins un jour de retard", () => {
  assert.equal(isLate({ status: "TODO", date: "2026-10-26" }, "2026-10-26"), false);
  assert.equal(isLate({ status: "TODO", date: "2026-10-26" }, "2026-10-27"), true);
});

test("à faire aujourd'hui : en cours, et datée du jour", () => {
  assert.equal(isDueToday({ status: "TODO", date: "2026-10-27" }, "2026-10-27"), true);
  assert.equal(isDueToday({ status: "Progress", date: "2026-10-27" }, "2026-10-27"), true);
  assert.equal(isDueToday({ status: "Done", date: "2026-10-27" }, "2026-10-27"), false);
  assert.equal(isDueToday({ status: "Cancel", date: "2026-10-27" }, "2026-10-27"), false);
  assert.equal(isDueToday({ status: "TODO", date: "2026-10-26" }, "2026-10-27"), false); // déjà en retard
  assert.equal(isDueToday({ status: "TODO", date: "2026-10-28" }, "2026-10-27"), false); // demain
});

test("le libellé du retard dit le nombre de jours", () => {
  assert.equal(lateLabel(1), "En retard de 1 jour");
  assert.equal(lateLabel(3), "En retard de 3 jours");
});

test("le nombre d'actions en retard dans une liste", () => {
  const actions = [
    { status: "TODO", date: "2026-10-20" },
    { status: "Progress", date: "2026-10-26" },
    { status: "TODO", date: "2026-10-27" },
    { status: "Done", date: "2020-01-01" },
  ];
  assert.equal(lateCount(actions, "2026-10-27"), 2);
  assert.equal(lateCount([], "2026-10-27"), 0);
});

test("la bannière dit aussi combien d'actions en cours sont en retard", () => {
  assert.equal(openLabel(5, 2), "5 actions en cours · 2 en retard");
  assert.equal(openLabel(1, 1), "1 action en cours · 1 en retard");
  assert.equal(openLabel(3, 0), "3 actions en cours");
  assert.equal(openLabel(3), "3 actions en cours");
  assert.equal(openLabel(0, 0), "Aucune action en cours");
});

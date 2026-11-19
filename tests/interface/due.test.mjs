// Les échéances, communes au CRM et au Kanban : jours de retard, « à faire aujourd'hui », et ce que dit la pastille.
import test from "node:test";
import assert from "node:assert/strict";
import { daysPast, dueFlag, lateLabel } from "../../web/due.js";

test("jours de retard : des jours calendaires, 0 le jour même et avant l'échéance", () => {
  assert.equal(daysPast("2026-10-20", "2026-10-27"), 7);
  assert.equal(daysPast("2026-10-27", "2026-10-27"), 0);
  assert.equal(daysPast("2026-10-28", "2026-10-27"), 0);
  assert.equal(daysPast("2026-03-28", "2026-03-30"), 2); // le changement d'heure ne décale rien
});

test("le libellé du retard", () => {
  assert.equal(lateLabel(1), "En retard de 1 jour");
  assert.equal(lateLabel(3), "En retard de 3 jours");
});

test("la pastille d'une échéance : en retard, aujourd'hui, ou la date", () => {
  assert.deepEqual(dueFlag("2026-10-24", "2026-10-27"), { kind: "late", text: "En retard de 3 jours" });
  assert.deepEqual(dueFlag("2026-10-27", "2026-10-27"), { kind: "today", text: "À faire aujourd'hui" });
  assert.deepEqual(dueFlag("2026-10-30", "2026-10-27"), { kind: "later", text: "2026-10-30" });
});

test("sans échéance, pas de pastille ; terminée, la date seulement, jamais de retard", () => {
  assert.equal(dueFlag("", "2026-10-27"), null);
  assert.deepEqual(dueFlag("2026-10-20", "2026-10-27", true), { kind: "later", text: "2026-10-20" });
});

// Dates de l'appareil, aux formats du wiki : « AAAA-MM-JJ », « AAAA-MM-JJ HH:MM », « AAAA-MM ».
import test from "node:test";
import assert from "node:assert/strict";
import { dateTime, month, today } from "../../web/dates.js";

const MORNING = new Date(2026, 10, 2, 9, 5); // le 2 novembre 2026 à 9 h 05

test("le jour, avec des zéros devant", () => assert.equal(today(MORNING), "2026-11-02"));
test("le jour, à 23 h 59, reste le même jour", () => assert.equal(today(new Date(2026, 9, 6, 23, 59)), "2026-10-06"));
test("le jour et l'heure, avec des zéros devant", () => assert.equal(dateTime(MORNING), "2026-11-02 09:05"));
test("le mois, avec un zéro devant", () => assert.equal(month(new Date(2026, 0, 31)), "2026-01"));
test("sans date donnée, c'est maintenant", () => assert.match(dateTime(), /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/));

// Les colonnes d'une page : les blocs entre un repère d'ouverture et un repère de fin sont regroupés par colonne.
import { test } from "node:test";
import assert from "node:assert/strict";
import { groupColumns } from "../../web/column-groups.js";

const mark = (role, title = "") => ({ type: "columns", role, title });
const text = (t) => ({ type: "paragraph", spans: [{ text: t, marks: [] }] });

test("sans colonnes, chaque bloc garde sa position", () => {
  assert.deepEqual(groupColumns([text("a"), text("b")]), [
    { block: text("a"), index: 0 },
    { block: text("b"), index: 1 },
  ]);
});

test("les blocs entre deux repères de colonne forment une colonne", () => {
  const blocks = [text("avant"), mark("start"), mark("column", "Un"), text("a"), mark("column", "Deux"), text("b"), text("c"), mark("end"), text("après")];
  assert.deepEqual(groupColumns(blocks), [
    { block: text("avant"), index: 0 },
    {
      columns: {
        start: { block: mark("start"), index: 1 },
        before: [],
        columns: [
          { marker: { block: mark("column", "Un"), index: 2 }, items: [{ block: text("a"), index: 3 }] },
          { marker: { block: mark("column", "Deux"), index: 4 }, items: [{ block: text("b"), index: 5 }, { block: text("c"), index: 6 }] },
        ],
        end: { block: mark("end"), index: 7 },
      },
    },
    { block: text("après"), index: 8 },
  ]);
});

test("des colonnes sans repère de fin se terminent avec la page", () => {
  const [group] = groupColumns([mark("start"), mark("column", "Un"), text("a")]);
  assert.equal(group.columns.end, null);
  assert.equal(group.columns.columns[0].items.length, 1);
});

test("les blocs entre l'ouverture et la première colonne restent dans le groupe, sans colonne", () => {
  const [group] = groupColumns([mark("start"), text("perdu"), mark("column", "Un"), mark("end")]);
  assert.deepEqual(group.columns.before, [{ block: text("perdu"), index: 1 }]);
});

test("un repère de colonne hors de colonnes est un bloc ordinaire", () => {
  assert.deepEqual(groupColumns([mark("column", "Seul"), mark("end")]), [
    { block: mark("column", "Seul"), index: 0 },
    { block: mark("end"), index: 1 },
  ]);
});

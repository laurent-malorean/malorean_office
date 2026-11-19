// Le wiki ouvert sans workspace dans son adresse revient au dernier workspace ouvert sur l'appareil.
import { test } from "node:test";
import assert from "node:assert/strict";
import { openingWorkspace } from "../../web/last-workspace.js";

const workspaces = [{ name: "LDE-CONTEXT" }, { name: "anglais" }, { name: "moblility" }];

test("le dernier workspace ouvert est celui où l'on revient", () => {
  assert.equal(openingWorkspace(workspaces, "moblility").name, "moblility");
});

test("la première fois, ou s'il n'existe plus : le premier de la liste", () => {
  assert.equal(openingWorkspace(workspaces, null).name, "LDE-CONTEXT");
  assert.equal(openingWorkspace(workspaces, "supprimé").name, "LDE-CONTEXT");
});

test("sans aucun workspace : aucun", () => {
  assert.equal(openingWorkspace([], "moblility"), null);
});

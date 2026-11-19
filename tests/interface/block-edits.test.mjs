// Éditeur de blocs : envoyer une opération sur un bloc ; si la page a changé ailleurs, elle est refaite sur la
// nouvelle version (rebase-edit.js), et rien de ce qui a été saisi n'est perdu.
import { test } from "node:test";
import assert from "node:assert/strict";
import { blockEdits } from "../../web/block-edits.js";

function server(sources) {
  const s = { page: { id: "p", version: "v1", sources }, posts: [] };
  s.api = async (url, { method = "GET", body } = {}) => {
    if (method === "GET") return structuredClone(s.page);
    s.posts.push(body);
    if (body.version !== s.page.version) throw Object.assign(new Error("modifiée entre-temps"), { status: 409 });
    const sources = [...s.page.sources];
    if (body.action === "replace") sources.splice(body.position, 1, body.markdown);
    if (body.action === "insert") sources.splice(body.position, 0, body.markdown);
    if (body.action === "delete") sources.splice(body.position, 1);
    s.page = { ...s.page, sources, version: `v${Number(s.page.version.slice(1)) + 1}` };
    return structuredClone(s.page);
  };
  return s;
}

function client(s) {
  const seen = { pages: [], messages: [] };
  const edits = blockEdits({
    api: s.api, workspace: "doc", pageId: "p",
    notify: (message, kind) => seen.messages.push([message, kind ?? "info"]),
    onChange: (page) => seen.pages.push(page),
  });
  return { edits, seen };
}

test("une opération part avec la version de la page, et la page renvoyée est affichée", async () => {
  const s = server(["a", "b"]);
  const { edits, seen } = client(s);
  const updated = await edits.send({ action: "replace", position: 1, markdown: "B" }, s.page);
  assert.deepEqual(updated.sources, ["a", "B"]);
  assert.deepEqual(seen.pages.map((p) => p.sources), [["a", "B"]]);
});

test("la page a changé ailleurs : l'opération est refaite là où le bloc se trouve maintenant", async () => {
  const s = server(["a", "b"]);
  const { edits, seen } = client(s);
  const shown = structuredClone(s.page);
  s.page = { ...s.page, version: "v2", sources: ["ajouté", "a", "b"] };
  const updated = await edits.send({ action: "replace", position: 1, markdown: "B" }, shown);
  assert.deepEqual(updated.sources, ["ajouté", "a", "B"]);
  assert.match(seen.messages[0][0], /nouvelle version/);
});

test("un bloc supprimé qui a changé ailleurs : rien n'est fait, la page est rechargée et on le dit", async () => {
  const s = server(["a"]);
  const { edits, seen } = client(s);
  const shown = structuredClone(s.page);
  s.page = { ...s.page, version: "v2", sources: ["autre"] };
  assert.equal(await edits.send({ action: "delete", position: 0 }, shown), null);
  assert.deepEqual(seen.pages.map((p) => p.sources), [["autre"]]);
  assert.equal(seen.messages[0][1], "error");
});

// Pages hors connexion : ce qui est gardé sur l'appareil (copie de chaque page choisie, page principale de chaque
// workspace, liste des workspaces), la mise à jour de tout, le retrait et l'effacement.
import { test } from "node:test";
import assert from "node:assert/strict";

import { offlinePages } from "../../web/offline-pages.js";

// Le stockage de l'appareil, en mémoire (dans le navigateur : IndexedDB).
function memoryStore() {
  const data = new Map();
  return {
    get: async (key) => data.get(key) ?? null,
    put: async (key, value) => void data.set(key, structuredClone(value)),
    delete: async (key) => void data.delete(key),
    all: async () => [...data.entries()].map(([key, value]) => ({ key, value })),
    clear: async () => data.clear(),
  };
}

const page = (id, title, text = "") => ({ id, title, version: `v-${text}`, blocks: [{ type: "paragraph", text }] });

// Le serveur, simulé : les pages par adresse ; une page absente répond 404 ; offline : le réseau est coupé.
function fakeServer(pages) {
  const server = { pages, offline: false, asked: [] };
  server.api = async (path) => {
    server.asked.push(path);
    if (server.offline) throw new TypeError("Failed to fetch");
    const found = server.pages[path];
    if (!found) throw Object.assign(new Error("Page introuvable."), { status: 404 });
    return found;
  };
  return server;
}

const clock = () => "2026-10-25T10:00:00.000Z";
const WORKSPACES = [{ name: "doc", main_page: "accueil" }, { name: "notes", main_page: "notes" }];

test("une page gardée est dans la liste de son workspace, avec sa copie et sa date", async () => {
  const offline = offlinePages(memoryStore(), { now: clock });

  await offline.keep("doc", page("accueil/listes", "Listes", "un"));
  await offline.keep("doc", page("accueil/callouts", "Callouts"));
  await offline.keep("notes", page("notes/idees", "Idées"));

  assert.deepEqual((await offline.list("doc")).map((c) => c.title), ["Callouts", "Listes"]);
  const copy = await offline.copy("doc", "accueil/listes");
  assert.equal(copy.page.blocks[0].text, "un");
  assert.equal(copy.savedAt, "2026-10-25T10:00:00.000Z");
  assert.ok(await offline.isKept("doc", "accueil/listes"));
  assert.ok(!(await offline.isKept("notes", "accueil/listes")));
});

test("la page principale d'un workspace est gardée sans entrer dans la liste", async () => {
  const offline = offlinePages(memoryStore(), { now: clock });

  await offline.keepMain("doc", page("accueil", "Accueil"));

  assert.deepEqual(await offline.list("doc"), []);
  assert.equal((await offline.copy("doc", "accueil")).title, "Accueil");
  assert.ok(!(await offline.isKept("doc", "accueil")));
  assert.deepEqual([...(await offline.available("doc"))], ["accueil"]);
});

test("une page retirée n'a plus de copie ; la page elle-même n'est pas touchée", async () => {
  const offline = offlinePages(memoryStore(), { now: clock });
  await offline.keep("doc", page("accueil/listes", "Listes"));

  await offline.remove("doc", "accueil/listes");

  assert.deepEqual(await offline.list("doc"), []);
  assert.equal(await offline.copy("doc", "accueil/listes"), null);
});

test("les workspaces sont retenus pour en changer hors connexion", async () => {
  const offline = offlinePages(memoryStore(), { now: clock });

  await offline.saveWorkspaces(WORKSPACES);

  assert.deepEqual(await offline.workspaces(), WORKSPACES);
});

test("tout mettre à jour relit chaque page gardée et la page principale de chaque workspace", async () => {
  const offline = offlinePages(memoryStore(), { now: clock });
  await offline.saveWorkspaces(WORKSPACES);
  await offline.keep("doc", page("accueil/listes", "Listes", "ancien"));
  const server = fakeServer({
    "/workspaces/doc/pages/accueil": page("accueil", "Accueil"),
    "/workspaces/notes/pages/notes": page("notes", "Notes"),
    "/workspaces/doc/pages/accueil/listes": page("accueil/listes", "Listes", "nouveau"),
  });

  const result = await offline.update(server.api);

  assert.deepEqual(result, { updated: 3, missing: [] });
  assert.equal((await offline.copy("doc", "accueil/listes")).page.blocks[0].text, "nouveau");
  assert.equal((await offline.copy("notes", "notes")).title, "Notes");
});

test("une page gardée qui n'existe plus (déplacée, à la corbeille) est signalée introuvable, sa copie reste", async () => {
  const offline = offlinePages(memoryStore(), { now: clock });
  await offline.saveWorkspaces([WORKSPACES[0]]);
  await offline.keep("doc", page("accueil/listes", "Listes", "ancien"));
  const server = fakeServer({ "/workspaces/doc/pages/accueil": page("accueil", "Accueil") });

  const result = await offline.update(server.api);

  assert.deepEqual(result.missing, ["Listes"]);
  const [copy] = await offline.list("doc");
  assert.ok(copy.missing);
  assert.equal(copy.page.blocks[0].text, "ancien");
});

test("sans réseau, la mise à jour échoue et les copies restent telles quelles", async () => {
  const offline = offlinePages(memoryStore(), { now: clock });
  await offline.saveWorkspaces([WORKSPACES[0]]);
  await offline.keep("doc", page("accueil/listes", "Listes", "ancien"));
  const server = fakeServer({});
  server.offline = true;

  await assert.rejects(offline.update(server.api));

  assert.equal((await offline.copy("doc", "accueil/listes")).page.blocks[0].text, "ancien");
  assert.ok(!(await offline.list("doc"))[0].missing);
});

test("à la déconnexion, tout est effacé de l'appareil", async () => {
  const offline = offlinePages(memoryStore(), { now: clock });
  await offline.saveWorkspaces(WORKSPACES);
  await offline.keep("doc", page("accueil/listes", "Listes"));
  await offline.keepMain("doc", page("accueil", "Accueil"));

  await offline.clear();

  assert.deepEqual(await offline.workspaces(), []);
  assert.deepEqual(await offline.list("doc"), []);
  assert.equal(await offline.copy("doc", "accueil"), null);
});

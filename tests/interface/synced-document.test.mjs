// Un document de l'interface (carte mentale, tableau Kanban) enregistré entier sur le serveur, avec sa version.
import { test } from "node:test";
import assert from "node:assert/strict";
import { syncedDocument } from "../../web/synced-document.js";

// Un serveur simulé : un contenu et sa version ; on peut couper le réseau, provoquer un conflit, retenir une relecture.
function server(content = { items: [] }) {
  const s = { content, version: 1, puts: [], cut: false, held: null };
  s.api = async (url, { method = "GET", body } = {}) => {
    if (s.cut) throw new TypeError("Failed to fetch");
    if (method === "PUT") {
      s.puts.push(body);
      if (body.version !== `v${s.version}`) throw Object.assign(new Error("modifiée entre-temps"), { status: 409 });
      s.content = { items: body.items };
      s.version += 1;
      return { version: `v${s.version}` };
    }
    const answer = { ...structuredClone(s.content), version: `v${s.version}` };
    if (s.held) await s.held;
    return answer;
  };
  s.changeElsewhere = (items) => ((s.content = { items }), (s.version += 1));
  return s;
}

function open(s, options = {}) {
  const screen = { items: [...s.content.items], adopted: [], messages: [] };
  const doc = syncedDocument({
    api: s.api,
    url: "/doc",
    field: "items",
    version: `v${s.version}`,
    content: () => screen.items,
    plain: (items) => structuredClone(items),
    adopt: (fresh, { external }) => (screen.items = fresh.items, screen.adopted.push({ items: fresh.items, external })),
    notify: (message) => screen.messages.push(message),
    labels: { kept: "Gardé à l'écran.", reloaded: "Rechargé." },
    ...options,
  });
  return { doc, screen };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

test("les enregistrements partent un à la fois, chacun avec la version rendue par le précédent", async () => {
  const s = server();
  const { doc, screen } = open(s);
  screen.items.push("a");
  doc.save();
  screen.items.push("b");
  await doc.save();
  assert.deepEqual(s.puts.map((p) => [p.version, p.items]), [["v1", ["a"]], ["v2", ["a", "b"]]]);
});

test("une relecture après l'enregistrement donne ce que le serveur a fait du contenu", async () => {
  const s = server();
  const { doc, screen } = open(s);
  screen.items.push("a");
  await doc.save({ reload: true });
  assert.deepEqual(screen.adopted, [{ items: ["a"], external: false }]);
});

test("une relecture arrivée après un nouveau changement n'est pas prise", async () => {
  const s = server();
  const { doc, screen } = open(s);
  let release;
  screen.items.push("a");
  s.held = new Promise((resolve) => (release = resolve));
  const first = doc.save({ reload: true });
  await settle();
  screen.items.push("b"); // changé pendant la relecture
  const second = doc.save();
  s.held = null;
  release();
  await Promise.all([first, second]);
  assert.deepEqual(screen.adopted, []);
  assert.deepEqual(screen.items, ["a", "b"]);
  assert.deepEqual(s.content.items, ["a", "b"]);
});

test("sans réponse du serveur, le contenu reste à l'écran et part avec l'enregistrement suivant", async () => {
  const s = server();
  const { doc, screen } = open(s);
  s.cut = true;
  screen.items.push("a");
  await doc.save();
  s.cut = false;
  screen.items.push("b");
  await doc.save();
  assert.deepEqual(screen.messages, ["Failed to fetch Gardé à l'écran."]);
  assert.deepEqual([screen.adopted, s.content.items], [[], ["a", "b"]]);
});

test("changé ailleurs entre-temps : le conflit est résolu par l'écran, puis enregistré sur la nouvelle version", async () => {
  const s = server({ items: ["x"] });
  const { doc, screen } = open(s);
  s.changeElsewhere(["x", "d'ailleurs"]);
  screen.items.push("à moi");
  await doc.save({ resolve: (fresh, sent) => [...fresh.items, sent.at(-1)] });
  assert.deepEqual(s.content.items, ["x", "d'ailleurs", "à moi"]);
  assert.deepEqual(screen.items, ["x", "d'ailleurs", "à moi"]);
});

test("un conflit que l'écran ne sait pas résoudre recharge le contenu du serveur, et le dit", async () => {
  const s = server({ items: ["x"] });
  const { doc, screen } = open(s);
  s.changeElsewhere(["d'ailleurs"]);
  screen.items.push("à moi");
  await doc.save();
  assert.deepEqual(screen.items, ["d'ailleurs"]);
  assert.deepEqual(screen.messages, ["modifiée entre-temps Rechargé."]);
});

test("un changement fait ailleurs est relu ; nos propres enregistrements, non", async () => {
  const s = server();
  const { doc, screen } = open(s);
  screen.items.push("a");
  await doc.save();
  await doc.refresh();
  assert.deepEqual(screen.adopted, []);
  s.changeElsewhere(["a", "d'ailleurs"]);
  await doc.refresh();
  assert.deepEqual(screen.adopted, [{ items: ["a", "d'ailleurs"], external: true }]);
});

test("pendant une saisie, la relecture attend sa fin", async () => {
  const s = server();
  let typing = true;
  const { doc, screen } = open(s, { paused: () => typing });
  s.changeElsewhere(["d'ailleurs"]);
  await doc.refresh();
  assert.deepEqual(screen.adopted, []);
  typing = false;
  await doc.resume();
  assert.deepEqual(screen.items, ["d'ailleurs"]);
});

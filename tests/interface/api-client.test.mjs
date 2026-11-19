// Le client du serveur : les adresses, les erreurs (même sans JSON), la session expirée, l'envoi d'un fichier.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createApi, pageUrl, workspaceUrl } from "../../web/api-client.js";

const sent = [];
function answer(status, body, contentType = "application/json") {
  globalThis.fetch = async (url, options) => {
    sent.push({ url, options });
    return {
      status, ok: status >= 200 && status < 300, statusText: status === 502 ? "Bad Gateway" : "",
      headers: { get: (name) => (name.toLowerCase() === "content-type" ? contentType : null) },
      json: async () => JSON.parse(body),
      text: async () => body,
    };
  };
}

test("les adresses : workspace et page encodés morceau par morceau", () => {
  assert.equal(workspaceUrl("mes notes", "search"), "/workspaces/mes%20notes/search");
  assert.equal(pageUrl("doc", "pages", "accueil/été & co"), "/workspaces/doc/pages/accueil/%C3%A9t%C3%A9%20%26%20co");
});

test("une réponse JSON est rendue ; le corps envoyé est du JSON", async () => {
  answer(200, '{"ok": true}');
  const api = createApi();
  assert.deepEqual(await api("/x", { method: "PUT", body: { a: 1 } }), { ok: true });
  assert.equal(sent.at(-1).url, "/api/x");
  assert.equal(sent.at(-1).options.body, '{"a":1}');
});

test("une erreur du wiki donne son message ; une erreur d'un relais (page HTML) donne son statut", async () => {
  answer(409, '{"detail": "La page a été modifiée entre-temps."}');
  await assert.rejects(createApi()("/x"), { status: 409, message: "La page a été modifiée entre-temps." });
  answer(502, "<html>Bad Gateway</html>", "text/html");
  await assert.rejects(createApi()("/x"), { status: 502, message: "Le serveur ne répond pas (502 Bad Gateway)." });
});

test("session expirée : l'écran de connexion est demandé", async () => {
  let asked = 0;
  answer(401, '{"detail": "Connexion requise."}');
  await assert.rejects(createApi({ onUnauthorized: () => asked++ })("/x"), { status: 401 });
  assert.equal(asked, 1);
});

test("un fichier est envoyé tel quel, sans être transformé en JSON", async () => {
  answer(201, '{"path": "accueil/rapport.pdf"}');
  const file = { name: "rapport.pdf" };
  assert.deepEqual(await createApi()("/upload", { method: "POST", file }), { path: "accueil/rapport.pdf" });
  assert.equal(sent.at(-1).options.body, file);
  assert.deepEqual(sent.at(-1).options.headers, {});
});

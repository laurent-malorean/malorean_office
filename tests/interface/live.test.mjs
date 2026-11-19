// Mise à jour en direct : une connexion refusée par le serveur (le navigateur ne réessaie plus de lui-même).
import { test } from "node:test";
import assert from "node:assert/strict";

// Un navigateur simulé : la connexion aux changements (EventSource), la page, et la réponse du serveur à /api/session.
const opened = [];
class FakeEventSource {
  static CLOSED = 2;
  constructor(url) {
    this.url = url;
    this.readyState = 0;
    this.listeners = {};
    opened.push(this);
  }
  addEventListener(name, listener) {
    (this.listeners[name] ??= []).push(listener);
  }
  close() {
    this.readyState = FakeEventSource.CLOSED;
  }
  refused() {
    this.readyState = FakeEventSource.CLOSED;
    this.listeners.error?.forEach((listener) => listener());
  }
}
let sessionStatus = 200;
globalThis.EventSource = FakeEventSource;
globalThis.document = { visibilityState: "visible", addEventListener() {} };
globalThis.fetch = async () => ({ status: sessionStatus });
globalThis.setTimeout = (callback) => (callback(), 0); // pas d'attente dans les tests
globalThis.clearTimeout = () => {};

const live = await import("../../web/live.js");
const settle = () => new Promise((resolve) => setImmediate(resolve));

test("refusée alors que la session est valide : rebranchée, et ce qui a changé entre-temps est relu", async () => {
  let reread = 0;
  live.watchWorkspace("doc", () => {}, () => reread++);
  opened.at(-1).refused();
  await settle();
  assert.equal(opened.length, 2);
  assert.equal(reread, 1);
});

test("refusée parce que la session a expiré : l'écran de connexion est demandé, sans se rebrancher", async () => {
  let expired = 0;
  live.onSessionExpired(() => expired++);
  live.watchWorkspace("notes", () => {}, () => {});
  const count = opened.length;
  sessionStatus = 401;
  opened.at(-1).refused();
  await settle();
  assert.equal(expired, 1);
  assert.equal(opened.length, count);
});

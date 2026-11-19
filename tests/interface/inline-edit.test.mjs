// Saisie sur place : Entrée ou sortie du champ valide, Échap annule, et un seul des deux a lieu.
import test from "node:test";
import assert from "node:assert/strict";
import { settleOnce } from "../../web/inline-edit.js";

function fakeInput() {
  const listeners = {};
  return { addEventListener: (type, fn) => (listeners[type] = fn), press: (key) => listeners.keydown({ key }), leave: () => listeners.blur() };
}

test("Entrée valide", () => {
  const input = fakeInput();
  const calls = [];
  settleOnce(input, (keep) => calls.push(keep));
  input.press("Enter");
  assert.deepEqual(calls, [true]);
});

test("Échap annule", () => {
  const input = fakeInput();
  const calls = [];
  settleOnce(input, (keep) => calls.push(keep));
  input.press("Escape");
  assert.deepEqual(calls, [false]);
});

test("sortir du champ valide", () => {
  const input = fakeInput();
  const calls = [];
  settleOnce(input, (keep) => calls.push(keep));
  input.leave();
  assert.deepEqual(calls, [true]);
});

test("une autre touche ne fait rien", () => {
  const input = fakeInput();
  const calls = [];
  settleOnce(input, (keep) => calls.push(keep));
  input.press("a");
  assert.deepEqual(calls, []);
});

test("le premier geste l'emporte : Échap puis la sortie du champ n'enregistre pas", () => {
  const input = fakeInput();
  const calls = [];
  settleOnce(input, (keep) => calls.push(keep));
  input.press("Escape");
  input.leave();
  input.press("Enter");
  assert.deepEqual(calls, [false]);
});

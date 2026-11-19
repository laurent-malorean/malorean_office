// Dictée : le moteur du navigateur (reconnaissance vocale), avec une fausse reconnaissance, sans navigateur.
import { test } from "node:test";
import assert from "node:assert/strict";
import { webSpeechEngine } from "../../web/dictation-engines.js";

// Une fausse reconnaissance vocale, que le test pilote : parler, se faire couper, échouer.
function fakeRecognition() {
  const sessions = [];
  class Fake {
    constructor() {
      sessions.push(this);
    }
    start() {
      this.started = true;
    }
    stop() {
      this.onend();
    }
    say(text, isFinal = true) {
      this.onresult({ resultIndex: 0, results: [Object.assign([{ transcript: text }], { isFinal })] });
    }
    cut() {
      this.onend();
    }
    fail(code, message) {
      this.onerror({ error: code, message });
      this.onend();
    }
  }
  return { Fake, sessions };
}

function listen(engine, lang = "fr-FR") {
  const events = [];
  engine.start({
    lang,
    onInterim: (text) => events.push(["interim", text]),
    onFinal: (text) => events.push(["final", text]),
    onEnd: () => events.push(["end"]),
    onError: (message) => events.push(["error", message]),
  });
  return events;
}

test("sans reconnaissance vocale dans le navigateur, il n'y a pas de moteur", () => {
  assert.equal(webSpeechEngine(undefined), null);
});

test("la reconnaissance démarre dans la langue demandée, en continu, avec le texte provisoire", () => {
  const { Fake, sessions } = fakeRecognition();
  listen(webSpeechEngine(Fake), "fr-FR");
  const [session] = sessions;
  assert.deepEqual([session.started, session.lang, session.continuous, session.interimResults], [true, "fr-FR", true, true]);
});

test("le texte provisoire est proposé, puis remplacé par le texte définitif", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake));
  sessions[0].say("bonjour à", false);
  sessions[0].say("bonjour à tous", true);
  assert.deepEqual(events, [["interim", "bonjour à"], ["final", "bonjour à tous"], ["interim", ""]]);
});

test("quand le navigateur coupe sans erreur, la dictée repart toute seule", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake, () => 0));
  sessions[0].cut();
  assert.equal(sessions.length, 2);
  assert.equal(sessions[1].started, true);
  assert.equal(events.some(([kind]) => kind === "end"), false);
});

test("arrêter la dictée la termine, une seule fois, sans la relancer", () => {
  const { Fake, sessions } = fakeRecognition();
  const engine = webSpeechEngine(Fake);
  const events = listen(engine);
  engine.stop();
  assert.equal(sessions.length, 1);
  assert.deepEqual(events.filter(([kind]) => kind === "end"), [["end"]]);
});

test("une session où rien n'a été entendu arrête la dictée et le dit", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake));
  sessions[0].fail("no-speech");
  assert.equal(sessions.length, 1);
  const [, message] = events.find(([kind]) => kind === "error");
  assert.match(message, /Aucune voix entendue/);
  assert.match(message, /micro/);
  assert.deepEqual(events.at(-1), ["end"]);
});

test("Safari dit « aborted : no speech detected » : c'est la même chose qu'un silence", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake));
  sessions[0].fail("aborted", "no speech detected");
  assert.match(events.find(([kind]) => kind === "error")[1], /Aucune voix entendue/);
});

test("un silence après avoir été entendu arrête la dictée sans message", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake));
  sessions[0].say("j'ai parlé", true);
  sessions[0].fail("no-speech");
  assert.equal(events.some(([kind]) => kind === "error"), false);
  assert.deepEqual(events.at(-1), ["end"]);
});

test("un refus du navigateur arrête la dictée avec un message qui dit quoi faire", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake));
  sessions[0].fail("service-not-allowed");
  assert.equal(sessions.length, 1);
  const [, message] = events.find(([kind]) => kind === "error");
  assert.match(message, /écran d'accueil/);
  assert.match(message, /clavier/);
  assert.deepEqual(events.at(-1), ["end"]);
});

test("un micro refusé, absent ou sans réseau a son message", () => {
  for (const [code, expected] of [["not-allowed", /micro/], ["audio-capture", /micro/], ["network", /internet/]]) {
    const { Fake, sessions } = fakeRecognition();
    const events = listen(webSpeechEngine(Fake));
    sessions[0].fail(code);
    assert.match(events.find(([kind]) => kind === "error")[1], expected, code);
  }
});

test("trois coupures immédiates sans rien entendre arrêtent la dictée au lieu de boucler", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake, () => 0));
  sessions[0].cut();
  sessions[1].cut();
  sessions[2].cut();
  assert.equal(sessions.length, 3);
  assert.equal(events.some(([kind]) => kind === "error"), true);
  assert.deepEqual(events.at(-1), ["end"]);
});

test("une session qui a été entendue remet le compte des coupures à zéro", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake, () => 0));
  sessions[0].cut();
  sessions[1].cut();
  sessions[2].say("je parle", true);
  sessions[2].cut();
  sessions[3].cut();
  assert.equal(sessions.length, 5);
  assert.equal(events.some(([kind]) => kind === "error"), false);
});

test("le moteur dit quand le micro s'ouvre et quand une voix est entendue", () => {
  const { Fake, sessions } = fakeRecognition();
  const states = [];
  webSpeechEngine(Fake).start({ lang: "fr-FR", onInterim() {}, onFinal() {}, onEnd() {}, onError() {}, onState: (state) => states.push(state) });
  sessions[0].onaudiostart();
  sessions[0].onspeechstart();
  assert.deepEqual(states, ["audio", "speech"]);
});

test("sans écouteur d'état, le moteur marche comme avant", () => {
  const { Fake, sessions } = fakeRecognition();
  listen(webSpeechEngine(Fake));
  assert.doesNotThrow(() => (sessions[0].onaudiostart(), sessions[0].onspeechstart()));
});

test("une erreur inconnue du navigateur est écrite avec son code et son texte, pour savoir d'où elle vient", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake));
  sessions[0].fail("aborted", "Another request is started");
  const [, message] = events.find(([kind]) => kind === "error");
  assert.match(message, /aborted/);
  assert.match(message, /Another request is started/);
});

test("une erreur inconnue sans texte est écrite avec son code seul", () => {
  const { Fake, sessions } = fakeRecognition();
  const events = listen(webSpeechEngine(Fake));
  sessions[0].fail("aborted");
  assert.match(events.find(([kind]) => kind === "error")[1], /\(aborted\)/);
});

// Dictée : les moteurs, ce qui transforme la voix en texte. Un moteur se démarre avec
//   start({ lang, onInterim(texte), onFinal(texte), onEnd(), onError(message) })
// (onState("audio" | "speech") est facultatif : le micro s'est ouvert, une voix est entendue) et s'arrête avec stop().
// Le premier moteur est la reconnaissance du navigateur ; un autre (Whisper sur le serveur)
// pourra s'ajouter sans toucher aux écrans.

const MESSAGES = {
  "not-allowed": "Le micro est refusé : autorisez-le dans les réglages du navigateur.",
  "audio-capture": "Aucun micro n'a été trouvé.",
  "service-not-allowed":
    "La dictée du navigateur n'est pas disponible ici (c'est le cas d'une application ajoutée à l'écran d'accueil). Utilisez le micro du clavier.",
  "language-not-supported": "Le navigateur ne dicte pas dans cette langue.",
  network: "La dictée a besoin d'internet : pas de connexion.",
  "no-speech": "Aucune voix entendue : parlez dès que le bouton est rouge, et vérifiez que le bon micro est choisi dans les réglages de l'appareil.",
  stalled: "La dictée s'arrête dès qu'elle démarre : utilisez le micro du clavier.",
};
const QUICK_END = 1000; // ms : une session coupée plus vite, sans rien entendre, ne compte pas comme une vraie
const MAX_QUICK_ENDS = 3;

// La reconnaissance vocale du navigateur (Web Speech) ; null s'il n'en a pas. Texte en direct, en continu : quand le
// navigateur coupe la session sans erreur, une autre repart, jusqu'à l'arrêt demandé. Un silence après avoir été entendu
// l'arrête sans bruit ; une session où rien n'a été entendu, ou un refus, l'arrête avec un message qui dit quoi faire.
export function webSpeechEngine(Recognition = globalThis.SpeechRecognition ?? globalThis.webkitSpeechRecognition, now = Date.now) {
  if (!Recognition) return null;
  let wanted = false;
  let current = null;
  let quickEnds = 0;
  let options = null;

  // detail : le texte de l'erreur donné par le navigateur (Safari y met la vraie cause d'un « aborted »)
  function finish(error, detail = "") {
    wanted = false;
    current = null;
    if (error) options.onError(MESSAGES[error] ?? `La dictée s'est arrêtée (${error}${detail ? ` : ${detail}` : ""}).`);
    options.onEnd();
  }

  function begin() {
    const session = new Recognition();
    current = session;
    const startedAt = now();
    let heard = false;
    let error = null;
    let detail = "";
    session.lang = options.lang;
    session.continuous = true;
    session.interimResults = true;
    session.onresult = (event) => {
      heard = true;
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        if (result.isFinal) options.onFinal(result[0].transcript);
        else interim += result[0].transcript;
      }
      options.onInterim(interim);
    };
    session.onaudiostart = () => options.onState?.("audio");
    session.onspeechstart = () => options.onState?.("speech");
    session.onerror = (event) => {
      error = event.error;
      detail = event.message ?? "";
    };
    session.onend = () => {
      if (current !== session) return; // une session déjà remplacée
      options.onInterim("");
      if (error === "aborted" && /no speech/i.test(detail)) error = "no-speech"; // Safari dit « aborted : no speech detected »
      if (!wanted || (error === "no-speech" && heard)) return finish();
      if (error) return finish(error, detail);
      quickEnds = !heard && now() - startedAt < QUICK_END ? quickEnds + 1 : 0;
      if (quickEnds >= MAX_QUICK_ENDS) return finish("stalled");
      begin();
    };
    try {
      session.start();
    } catch {
      finish("stalled");
    }
  }

  return {
    start(startOptions) {
      options = startOptions;
      wanted = true;
      quickEnds = 0;
      begin();
    },
    stop() {
      wanted = false;
      current?.stop();
    },
  };
}

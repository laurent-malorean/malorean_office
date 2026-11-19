// Mises à jour en direct : le serveur prévient quand une page du workspace change (« server-sent events »).
// La connexion n'est ouverte que quand l'onglet est visible : un navigateur limite à 6 les connexions
// simultanées vers un même site (en http), et un onglet caché n'a rien à afficher.

import { workspaceUrl } from "./api-client.js";

const RETRY_MS = 3000;

let source = null;
let watched = null; // { workspace, onPageChanged, onVisible }
let retry = null;
let sessionExpired = () => {};

// La connexion refusée par le serveur (session expirée, wiki redémarré…) : le navigateur ne réessaie plus de
// lui-même. La session est vérifiée : expirée, on le dit (écran de connexion) ; sinon on se rebranche un peu plus
// tard, et ce qui a pu changer entre-temps est relu.
export function onSessionExpired(callback) {
  sessionExpired = callback;
}

function connect() {
  disconnect();
  if (!watched || document.visibilityState !== "visible") return;
  const opened = new EventSource(`/api${workspaceUrl(watched.workspace, `events`)}`);
  source = opened;
  opened.addEventListener("page", (event) => watched?.onPageChanged(JSON.parse(event.data).page));
  opened.addEventListener("error", () => {
    if (opened.readyState !== EventSource.CLOSED || source !== opened) return; // le navigateur réessaie seul
    source = null;
    reconnectLater();
  });
}

async function reconnectLater() {
  try {
    const response = await fetch("/api/session");
    if (response.status === 401) return sessionExpired();
  } catch {
    /* pas de réponse : on réessaiera */
  }
  clearTimeout(retry);
  retry = setTimeout(() => {
    if (source || !watched) return;
    connect();
    watched?.onVisible(); // ce qui a changé pendant la coupure
  }, RETRY_MS);
}

function disconnect() {
  clearTimeout(retry);
  source?.close();
  source = null;
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    connect();
    watched?.onVisible(); // des changements ont pu arriver pendant que l'onglet était caché
  } else {
    disconnect();
  }
});

// onPageChanged(pageId) : une page du workspace a changé ; onVisible() : l'onglet redevient visible.
export function watchWorkspace(workspace, onPageChanged, onVisible) {
  const same = watched?.workspace === workspace && source;
  watched = { workspace, onPageChanged, onVisible };
  if (!same) connect();
}

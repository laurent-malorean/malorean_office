// Mises à jour en direct : le serveur prévient quand une page du workspace change (« server-sent events »).
// La connexion n'est ouverte que quand l'onglet est visible : un navigateur limite à 6 les connexions
// simultanées vers un même site (en http), et un onglet caché n'a rien à afficher.

let source = null;
let watched = null; // { workspace, onPageChanged }

function connect() {
  disconnect();
  if (!watched || document.visibilityState !== "visible") return;
  source = new EventSource(`/api/workspaces/${encodeURIComponent(watched.workspace)}/events`);
  source.addEventListener("page", (event) => watched?.onPageChanged(JSON.parse(event.data).page));
}

function disconnect() {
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

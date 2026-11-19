// Le wiki s'ouvre sans réseau : le navigateur garde ici les fichiers de l'interface (pas les données : les pages
// hors connexion sont gardées par l'interface elle-même, offline-pages.js).
// Avec réseau, chaque fichier est pris sur le serveur (la nouvelle interface après une mise à jour du wiki) et sa copie
// est renouvelée ; sans réseau, la copie sert. L'API n'est jamais servie d'ici.

const CACHE = "wiki-interface";
// Tous les fichiers de web/ (sauf celui-ci) : vérifié par tests/interface/test_offline_shell.py.
const SHELL = [
  "./",
  "api-client.js",
  "app.js",
  "attachments.js",
  "block-create.js",
  "block-editor.js",
  "block-edits.js",
  "block-handle.js",
  "block-model.js",
  "board-view.js",
  "callout-icons.js",
  "config.js",
  "confirm.js",
  "card-gestures.js",
  "confirm-typing.js",
  "dates.js",
  "due.js",
  "inline-edit.js",
  "line-input.js",
  "modal.js",
  "search-box.js",
  "selection.js",
  "text-search.js",
  "column-groups.js",
  "crm-colors.js",
  "crm-palette.js",
  "crm-model.js",
  "crm-drops.js",
  "crm-parts.js",
  "crm-quick-add.js",
  "crm-steps.js",
  "crm-projects.js",
  "crm-board.js",
  "crm-cards.js",
  "crm-filters.js",
  "crm-lists.js",
  "crm-sheets.js",
  "crm-week.js",
  "day-view.js",
  "crm.js",
  "dictation-button.js",
  "editable-text.js",
  "dictation-engines.js",
  "dictation-model.js",
  "dom.js",
  "file-drops.js",
  "index.html",
  "kanban-board.js",
  "last-workspace.js",
  "kanban-view.js",
  "comment-links.js",
  "header-visibility.js",
  "phone-bar.js",
  "live.js",
  "mindmap-export.js",
  "mindmap-layout.js",
  "mindmap-tree.js",
  "mindmap-view.js",
  "mindmap.js",
  "notify.js",
  "offline-db.js",
  "offline-pages.js",
  "offline-ui.js",
  "offline-view.js",
  "outline.js",
  "page-tools.js",
  "pending-saves.js",
  "properties.js",
  "rebase-edit.js",
  "render.js",
  "save-queue.js",
  "search.js",
  "shell.js",
  "sidebar-tree.js",
  "sidebar.js",
  "source-editor.js",
  "style.css",
  "synced-document.js",
  "text-editing.js",
  "trash-view.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(CACHE).then((cache) => cache.put(request.mode === "navigate" ? "./" : request, copy));
        }
        return response;
      })
      .catch(async () => (await caches.match(request.mode === "navigate" ? "./" : request, { ignoreSearch: true })) ?? Response.error()),
  );
});

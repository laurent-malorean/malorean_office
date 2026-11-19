// Pages hors connexion : ce qui est gardé sur l'appareil pour lire le wiki sans réseau, en lecture seule.
//   - la copie de chaque page choisie (« Mettre hors connexion »), avec sa date ;
//   - la page principale de chaque workspace, gardée d'office (elle n'entre pas dans la liste) ;
//   - la liste des workspaces, pour en changer hors connexion.
// Sans écran : le stockage (IndexedDB dans le navigateur, offline-db.js) et le serveur (api) sont donnés.

import { pageUrl } from "./api-client.js";

const WORKSPACES = "workspaces";
const pageKey = (workspace, pageId) => `page:${workspace}:${pageId}`;
const byTitle = (a, b) => a.title.localeCompare(b.title, "fr", { sensitivity: "base" });

// store : { get(clé), put(clé, valeur), delete(clé), all() → [{ key, value }], clear() }, tous asynchrones.
export function offlinePages(store, { now = () => new Date().toISOString() } = {}) {
  const copies = async (workspace) =>
    (await store.all())
      .filter(({ key }) => key.startsWith("page:") && (workspace === undefined || key.startsWith(`page:${workspace}:`)))
      .map(({ value }) => value);

  const save = (workspace, page, main) =>
    store.put(pageKey(workspace, page.id), { workspace, id: page.id, title: page.title, page, savedAt: now(), main, missing: false });

  return {
    keep: (workspace, page) => save(workspace, page, false),
    keepMain: (workspace, page) => save(workspace, page, true),
    remove: (workspace, pageId) => store.delete(pageKey(workspace, pageId)),
    copy: (workspace, pageId) => store.get(pageKey(workspace, pageId)),

    // Les pages choisies du workspace, par titre (sans sa page principale).
    list: async (workspace) => (await copies(workspace)).filter((c) => !c.main).sort(byTitle),

    // Choisie par la personne (la page principale, gardée d'office, ne compte pas).
    isKept: async (workspace, pageId) => {
      const copy = await store.get(pageKey(workspace, pageId));
      return Boolean(copy && !copy.main);
    },

    // Toutes les pages lisibles hors connexion dans ce workspace, page principale comprise.
    available: async (workspace) => new Set((await copies(workspace)).map((c) => c.id)),

    saveWorkspaces: (workspaces) => store.put(WORKSPACES, workspaces),
    workspaces: async () => (await store.get(WORKSPACES)) ?? [],

    // Relit la page principale de chaque workspace et chaque page choisie. Une page qui n'existe plus (déplacée, à la
    // corbeille) garde sa copie, marquée introuvable. Sans réseau : l'erreur remonte, les copies restent telles quelles.
    async update(api) {
      let updated = 0;
      const missing = [];
      for (const workspace of await this.workspaces()) {
        await this.keepMain(workspace.name, await api(pageUrl(workspace.name, "pages", workspace.main_page)));
        updated++;
      }
      for (const copy of await copies()) {
        if (copy.main) continue;
        try {
          await this.keep(copy.workspace, await api(pageUrl(copy.workspace, "pages", copy.id)));
          updated++;
        } catch (error) {
          if (error.status !== 404) throw error;
          await store.put(pageKey(copy.workspace, copy.id), { ...copy, missing: true });
          missing.push(copy.title);
        }
      }
      return { updated, missing };
    },

    clear: () => store.clear(),
  };
}

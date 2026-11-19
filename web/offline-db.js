// Le stockage de l'appareil pour les pages hors connexion (offline-pages.js) : une base IndexedDB, clé → valeur.
// Pas le localStorage : limité à quelques Mo, et il bloque l'affichage pendant qu'il lit ou écrit.

const NAME = "wiki-hors-connexion";
const STORE = "copies";

let opened = null;

function database() {
  opened ??= new Promise((resolve, reject) => {
    const request = indexedDB.open(NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => ((opened = null), reject(request.error));
  });
  return opened;
}

// Une opération sur le magasin : sa réponse quand la transaction est finie.
async function run(mode, work) {
  const db = await database();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE, mode);
    const request = work(transaction.objectStore(STORE));
    transaction.oncomplete = () => resolve(request?.result);
    transaction.onerror = () => reject(transaction.error);
  });
}

export const deviceStore = {
  get: async (key) => (await run("readonly", (s) => s.get(key))) ?? null,
  put: (key, value) => run("readwrite", (s) => s.put(value, key)).then(() => undefined),
  delete: (key) => run("readwrite", (s) => s.delete(key)).then(() => undefined),
  clear: () => run("readwrite", (s) => s.clear()).then(() => undefined),
  async all() {
    const db = await database();
    return new Promise((resolve, reject) => {
      const found = [];
      const transaction = db.transaction(STORE, "readonly");
      transaction.objectStore(STORE).openCursor().onsuccess = (event) => {
        const cursor = event.target.result;
        if (!cursor) return;
        found.push({ key: cursor.key, value: cursor.value });
        cursor.continue();
      };
      transaction.oncomplete = () => resolve(found);
      transaction.onerror = () => reject(transaction.error);
    });
  },
};

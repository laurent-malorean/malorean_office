// Un document de l'interface (carte mentale, tableau Kanban) enregistré entier sur le serveur, avec sa version.
// Un enregistrement à la fois, dans l'ordre. Règles communes, pour ne rien perdre de ce qui est fait à l'écran :
// - une relecture (après un enregistrement, ou parce que le document a changé ailleurs) n'est prise que si rien n'a
//   changé à l'écran depuis qu'elle a été demandée ;
// - sans réponse du serveur (coupure), le contenu reste à l'écran et part avec l'enregistrement suivant ;
// - changé ailleurs entre-temps (conflit) : l'écran résout (resolve), sinon le contenu du serveur est rechargé ;
// - pendant une saisie (paused), un changement fait ailleurs est relu à sa fin (resume).
//
// Options : api, url ; field (« roots », « columns ») ; version (celle du document ouvert) ; content() le contenu à
// l'écran ; plain(contenu) sa copie sans ce qui ne sert qu'à l'affichage ; adopt(document, { external }) pour montrer
// une version venue du serveur ; editing() : une saisie en cours, qu'une relecture ne doit pas interrompre ;
// paused() : relire plus tard (editing par défaut) ; notify ; labels { kept, reloaded, merged }.

import { saveQueue } from "./save-queue.js";

export function syncedDocument({
  api, url, field, version, content, plain, adopt, notify, labels,
  editing = () => false, paused = editing, onReload = () => {},
}) {
  const queue = saveQueue((error) => notify(`${error.message} ${labels.kept}`, "error"));
  let base = plain(content()); // le contenu tel que le serveur l'a, d'après le dernier échange
  let latest = base; // le dernier contenu donné à enregistrer (ou reçu)
  let pending = false; // changé ailleurs pendant une saisie : à relire à sa fin

  function take(fresh, external) {
    version = fresh.version;
    adopt(fresh, { external });
    base = latest = plain(content());
  }

  // reload : relire après l'enregistrement (le serveur met en forme, signe…) ; resolve(serveur, envoyé, base) :
  // le contenu à enregistrer sur la version du serveur en cas de conflit, ou null.
  function save({ reload = false, resolve = null } = {}) {
    const snapshot = plain(content());
    latest = snapshot;
    return queue(async () => {
      try {
        version = (await api(url, { method: "PUT", body: { version, [field]: snapshot } })).version;
        base = snapshot;
        if (reload && !editing()) {
          const fresh = await api(url);
          if (!editing() && latest === snapshot) take(fresh, false);
        }
      } catch (error) {
        if (!error.status) throw error; // pas de réponse : signalé, le contenu reste à l'écran
        const fresh = await api(url);
        const resolved = error.status === 409 && resolve ? resolve(fresh, snapshot, base) : null;
        if (resolved) {
          version = (await api(url, { method: "PUT", body: { version: fresh.version, [field]: resolved } })).version;
          if (labels.merged) notify(labels.merged);
          if (!editing()) take(await api(url), true); // la version d'ailleurs y est : elle ne s'annule pas
          return;
        }
        notify(`${error.message} ${labels.reloaded}`, "error");
        onReload();
        take(fresh, true);
      }
    });
  }

  // Le document a changé ailleurs (une IA, un autre onglet, Obsidian).
  function refresh() {
    if (paused()) {
      pending = true;
      return Promise.resolve();
    }
    return queue(async () => {
      const asked = latest;
      const fresh = await api(url);
      // Changé ici pendant la relecture : l'enregistrement qui suit verra le conflit et le résoudra.
      if (fresh.version !== version && !editing() && latest === asked) take(fresh, true);
    });
  }

  function resume() {
    if (!pending) return Promise.resolve();
    pending = false;
    return refresh();
  }

  return {
    save,
    refresh,
    resume,
    get latest() {
      return latest;
    },
    get changedMeanwhile() {
      return pending;
    },
  };
}

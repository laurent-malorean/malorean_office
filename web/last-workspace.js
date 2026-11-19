// Le dernier workspace ouvert sur l'appareil : le wiki ouvert sans workspace dans son adresse y revient. Gardé dans le
// navigateur (un simple nom) ; s'il n'existe plus, ou la première fois, c'est le premier workspace de la liste.

const KEY = "wiki.dernier-workspace";

// Le workspace où ouvrir le wiki : le dernier ouvert s'il existe encore, sinon le premier ; null sans aucun workspace.
export function openingWorkspace(workspaces, remembered) {
  return workspaces.find((w) => w.name === remembered) ?? workspaces[0] ?? null;
}

export function rememberedWorkspace() {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null; // stockage indisponible : le premier workspace
  }
}

export function rememberWorkspace(name) {
  try {
    localStorage.setItem(KEY, name);
  } catch {
    /* stockage indisponible : rien n'est gardé */
  }
}

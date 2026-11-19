// Hors connexion : pages gardées sur l'appareil, lues sans réseau en lecture seule.

import { $ } from "./dom.js";
import { notify } from "./notify.js";
import { OFFLINE, renderCopy, renderNotAvailable, renderOfflineList } from "./offline-view.js";
import { hideOutline, renderOutline } from "./outline.js";
import { breadcrumb, content, hidePageButtons, offlineButton, renderBreadcrumb, renderError } from "./shell.js";

// Sans réseau, fetch échoue sans réponse du serveur (pas de code HTTP).
export const isNetworkError = (error) => error?.status === undefined;

// offline : les pages gardées (offline-pages.js) ; renderSwitcher : le sélecteur de workspace de la barre latérale.
export function createOfflineUi({ api, offline, renderSwitcher }) {
  const offlineList = $("offline-list");

  let listedWorkspace = null; // le workspace dont la liste des pages gardées est affichée

  async function showOfflineList(workspace) {
    listedWorkspace = workspace;
    const copies = await offline.list(workspace).catch(() => []);
    if (listedWorkspace !== workspace) return;
    renderOfflineList(offlineList, copies, {
      onRemove: async (copy) => {
        await offline.remove(copy.workspace, copy.id);
        notify(`« ${copy.title} » n'est plus gardée hors connexion.`);
        showOfflineList(workspace);
        if (!offlineButton.hidden) setOfflineButton(await offline.isKept(workspace, currentPageId()));
      },
    });
  }

  // La page affichée (d'après l'adresse), pour le bouton « Mettre hors connexion ».
  function currentPageId() {
    return location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent).slice(1).join("/");
  }

  function setOfflineButton(kept) {
    const label = kept ? "Retirer du hors connexion" : "Mettre hors connexion";
    offlineButton.setAttribute("aria-label", label);
    offlineButton.title = label;
    offlineButton.classList.toggle("active", kept);
  }

  // Une page de texte (ni la page principale, gardée d'office, ni une carte, ni un tableau, ni le CRM) se met hors connexion ;
  // une page déjà gardée a sa copie renouvelée à chaque affichage, la page principale aussi.
  async function showOfflineButton(workspace, page, root) {
    const isMain = page.id === root.id;
    offlineButton.hidden = isMain || Boolean(page.mindmap || page.kanban || page.crm || page.crm_person || page.crm_company);
    try {
      if (isMain) await offline.keepMain(workspace, page);
      const kept = await offline.isKept(workspace, page.id);
      if (kept) await offline.keep(workspace, page);
      setOfflineButton(kept);
    } catch {
      /* stockage de l'appareil indisponible : le bouton reste, l'action le dira */
    }
    offlineButton.onclick = async () => {
      try {
        if (await offline.isKept(workspace, page.id)) {
          await offline.remove(workspace, page.id);
          setOfflineButton(false);
          notify(`« ${page.title} » n'est plus gardée hors connexion.`);
        } else {
          await offline.keep(workspace, page);
          setOfflineButton(true);
          notify(`« ${page.title} » est gardée hors connexion.`);
        }
      } catch {
        notify("Ce navigateur ne peut pas garder de pages hors connexion.", "error");
      }
      showOfflineList(workspace);
    };
  }

  async function updateOfflinePages({ quiet = false } = {}) {
    try {
      const { updated, missing } = await offline.update(api);
      if (!quiet) {
        notify(`Pages hors connexion mises à jour (${updated}).`);
        if (missing.length) notify(`Introuvables : ${missing.join(", ")}.`, "error");
      }
    } catch (error) {
      if (!quiet && error.status !== 401) notify("Pas de réseau : les pages hors connexion n'ont pas été mises à jour.", "error");
    }
    if (listedWorkspace) showOfflineList(listedWorkspace);
  }

  $("offline-update").addEventListener("click", () => updateOfflinePages());

  // La copie d'une page, avec ou sans réseau.
  async function showCopy(workspace, pageId, online) {
    hidePageButtons();
    hideOutline();
    const copy = await offline.copy(workspace, pageId);
    if (!copy) {
      document.title = "Page non disponible";
      breadcrumb.replaceChildren();
      return renderNotAvailable(content);
    }
    document.title = copy.title;
    renderBreadcrumb(workspace, copy.page.breadcrumb ?? [copy]);
    renderCopy(content, copy, { available: await offline.available(workspace), online });
    renderOutline();
  }

  // Sans réseau : les workspaces et les pages gardés sur l'appareil.
  async function routeOffline(workspace, rest) {
    document.body.classList.add("offline");
    const workspaces = await offline.workspaces();
    if (!workspaces.length) return renderError("Pas de réseau, et aucune page n'est gardée hors connexion sur cet appareil.");
    const known = workspaces.find((w) => w.name === workspace);
    const ws = known ?? workspaces[0];
    const path = known ? (rest[0] === OFFLINE ? rest.slice(1) : rest) : [];
    renderSwitcher(workspaces, ws.name);
    $("tree").replaceChildren();
    showOfflineList(ws.name);
    await showCopy(ws.name, path.length ? path.join("/") : ws.main_page, false);
  }

  // À la déconnexion, les pages gardées ne restent pas lisibles sur l'appareil.
  async function forgetCopies() {
    await offline.clear().catch(() => {});
    offlineList.replaceChildren();
  }

  return { showOfflineList, showOfflineButton, updateOfflinePages, showCopy, routeOffline, forgetCopies };
}

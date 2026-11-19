// Front de lecture : client de l'API, sans étape de build.
// Routes : #/  →  premier workspace ; #/<workspace>  →  sa page principale ; #/<workspace>/<page>  →  page.


import { createApi, pageUrl, workspaceUrl } from "./api-client.js";
import { $, el, pageHref } from "./dom.js";
import { renderBlocks } from "./render.js";
import { clearSearch, initSearch, setSearchWorkspace } from "./search.js";
import { attachBlockEditor, hasUnsavedBlock } from "./block-editor.js";
import { notify } from "./notify.js";
import { attachMindMap } from "./mindmap.js";
import { attachKanban } from "./kanban.js";
import { attachCrm, attachCrmCompany, attachCrmPerson } from "./crm.js";
import { renderProperties } from "./properties.js";
import { onSessionExpired } from "./live.js";
import { loadConfig } from "./config.js";
import { closeSourceEditor, hasUnsavedChanges, isSourceEditorOpen, openSourceEditor } from "./source-editor.js";
import { offlinePages } from "./offline-pages.js";
import { deviceStore } from "./offline-db.js";
import { OFFLINE } from "./offline-view.js";
import { createOfflineUi, isNetworkError } from "./offline-ui.js";
import { closeOutlineOverlay, hideOutline, renderOutline } from "./outline.js";
import { createPageTools } from "./page-tools.js";
import { createSidebar } from "./sidebar.js";
import { createSidebarTree } from "./sidebar-tree.js";
import { content, deleteButton, downloadLink, editButton, historyButton, renderBreadcrumb, renderError, trashLink, dayLink } from "./shell.js";
import { DAY, renderDay } from "./day-view.js";
import { renderTrash, TRASH } from "./trash-view.js";

// Le client du serveur (api-client.js) ; une session absente ou expirée : on demande de se connecter, puis on
// reprend où on en était.
const api = createApi({ onUnauthorized: () => showLogin() });

// Les pages gardées sur l'appareil pour les lire sans réseau (offline-pages.js).
const offline = offlinePages(deviceStore);

// Les parties de l'écran, chacune dans son module ; route() réaffiche la page à l'adresse courante.
const tree = createSidebarTree({ api });
const pageTools = createPageTools({ api, route: () => route() });
const sidebar = createSidebar({ api, closeOthers: () => (pageTools.closePickers(), closeOutlineOverlay()) });
const offlineUi = createOfflineUi({ api, offline, renderSwitcher: sidebar.renderSwitcher });

// --- Connexion ---

const loginScreen = $("login-screen");
const loginForm = $("login-form");
const loginError = $("login-error");

function showLogin() {
  if (!loginScreen.hidden) return;
  loginScreen.hidden = false;
  loginError.textContent = "";
  $("login-password").value = "";
  $("login-name").focus();
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const session = await api("/connexion", {
      method: "POST",
      body: { login: $("login-name").value.trim(), password: $("login-password").value },
    });
    loginScreen.hidden = true;
    $("session-login").textContent = session.login;
    route();
  } catch (error) {
    loginError.textContent = error.message;
    $("login-password").select();
  }
});

$("logout-button").addEventListener("click", async () => {
  if ((hasUnsavedChanges() || hasUnsavedBlock()) && !confirm("Abandonner les modifications non enregistrées ?")) return;
  await api("/deconnexion", { method: "POST" });
  await offlineUi.forgetCopies(); // les pages gardées ne restent pas lisibles sur l'appareil
  content.replaceChildren();
  showLogin();
});

async function showSessionLogin() {
  try {
    $("session-login").textContent = (await api("/session")).login;
  } catch {
    /* pas connecté : l'écran de connexion est déjà affiché */
  }
}

// --- Contenu ---

// En bas de page : les pages qui contiennent un lien vers celle-ci. Les trouver parcourt tout le wiki :
// seulement quand on les demande.
function renderBacklinks(workspace, page, after) {
  const section = el("section", { class: "backlinks" });
  const button = el("button", { type: "button", class: "backlinks-button" }, ["Pages qui pointent ici"]);
  button.onclick = async () => {
    button.disabled = true;
    try {
      const sources = await api(pageUrl(workspace, "backlinks", page.id));
      section.replaceChildren(
        el("h2", {}, ["Pages qui pointent ici"]),
        sources.length
          ? el("ul", { class: "page-list" }, sources.map((p) => el("li", {}, [el("a", { href: pageHref(workspace, p.id) }, [p.title])])))
          : el("p", { class: "backlinks-empty" }, ["Aucune page ne pointe ici."]),
      );
    } catch (error) {
      button.disabled = false;
      notify(error.message, "error");
    }
  };
  section.append(button);
  after.after(section);
}

function renderPage(workspace, page, root) {
  shownVersion = page.version;
  content.classList.toggle("wide", Boolean(page.mindmap || page.kanban || page.crm)); // carte, tableau et CRM prennent toute la largeur
  document.title = page.title;
  trashLink.classList.remove("current");
  dayLink.classList.remove("current");
  editButton.hidden = false;
  historyButton.hidden = false;
  downloadLink.hidden = false;
  downloadLink.href = `/api${pageUrl(workspace, "download", page.id)}`;
  pageTools.attach(workspace, page, root);
  // La page principale ne peut pas être supprimée.
  deleteButton.hidden = page.id === root.id;
  deleteButton.onclick = async () => {
    const detail = page.children.length ? " et ses pages enfants" : "";
    const nodata = page.crm_company ? " Ses personnes passeront à NODATA." : ""; // une entreprise d'un CRM
    if (!confirm(`Envoyer « ${page.title} »${detail} dans la corbeille ?${nodata}`)) return;
    try {
      await api(pageUrl(workspace, "pages", page.id), { method: "DELETE" });
      notify(`« ${page.title} » est dans la corbeille.`);
      // Une fiche d'un CRM (rangée dans un dossier) : retour au CRM ; sinon, à la page parente.
      const crmSheet = page.crm_company || page.crm_person || page.crm_action;
      location.hash = pageHref(workspace, page.breadcrumb.at(crmSheet ? -3 : -2).id);
    } catch (error) {
      notify(error.message, "error");
    }
  };
  editButton.onclick = () =>
    openSourceEditor({
      api,
      workspace,
      pageId: page.id,
      title: page.title,
      container: content,
      onClose: route,
    })
      .then(hideOutline)
      .catch((error) => renderError(error.message));
  renderBreadcrumb(workspace, page.breadcrumb);
  offlineUi.showOfflineButton(workspace, page, root);
  if (page.mindmap) return renderMindMapPage(workspace, page);
  if (page.kanban) return renderKanbanPage(workspace, page);
  if (page.crm) return renderCrmPage(workspace, page, attachCrm, (changed) => changed.startsWith(`${page.id}/`) || changed === page.id);
  if (page.crm_company) {
    const crm = `${page.id.split("/").slice(0, -2).join("/")}/`; // tout son CRM : ses personnes et leurs actions
    return renderCrmPage(workspace, page, attachCrmCompany, (changed) => changed.startsWith(crm));
  }
  if (page.crm_person) {
    const actions = `${page.id.split("/").slice(0, -2).join("/")}/actions/`; // le dossier des actions de son CRM
    return renderCrmPage(workspace, page, attachCrmPerson, (changed) => changed === page.id || changed.startsWith(actions));
  }
  const blocks = el("div", { class: "blocks" }, renderBlocks(page.blocks, { workspace, page }));
  // Une page enfant est un bloc comme un autre, à l'endroit de son lien. Celles qui n'ont pas de lien
  // (fichiers ajoutés à la main) s'affichent de la même façon, à la fin de la page.
  const children = el("div", { class: "children" }, [
    ...page.unlinked_children.map((p) =>
      el("p", { class: "block-paragraph" }, [el("a", { class: "link-page", href: pageHref(workspace, p.id) }, [p.title])]),
    ),
  ]);
  const properties = renderProperties({ workspace, page, api, onSaved: () => (notify("Propriété enregistrée."), route()) });
  content.replaceChildren(editableTitle(workspace, page), properties, blocks, children);
  attachBlockEditor({
    container: blocks,
    page,
    workspace,
    api,
    findPages: (query) => api(workspaceUrl(workspace, `find?q=${encodeURIComponent(query)}&in_path=false&limit=9`)),
    onChange: (updated) => renderPage(workspace, updated, root),
  });
  renderBacklinks(workspace, page, children);
  renderOutline();
  watchPendingTranscript(workspace, page);
  // Changée ailleurs (API, IA, Obsidian…) : la page se met à jour, ou un bandeau le signale pendant une saisie.
  const check = () => checkForNewVersion(workspace, page);
  tree.watch(workspace, (changed) => changed === page.id && check(), check);
}

// Une carte mentale : son titre, puis l'éditeur de carte (module à part) à la place des blocs.
function renderMindMapPage(workspace, page) {
  editButton.hidden = true; // son Markdown se modifie dans l'éditeur de carte
  hideOutline();
  const surface = el("div", { class: "mindmap-page" });
  content.replaceChildren(editableTitle(workspace, page), surface);
  attachMindMap({ container: surface, workspace, pageId: page.id, api })
    .then((mindmap) => {
      // Changée ailleurs (une IA, un autre onglet, Obsidian) : la carte se met à jour.
      tree.watch(workspace, (changed) => changed === page.id && relire(mindmap.refresh), () => relire(mindmap.refresh));
    })
    .catch((error) => renderError(error.message));
}

// Un tableau Kanban : son titre, puis le tableau (module à part) à la place des blocs.
function renderKanbanPage(workspace, page) {
  editButton.hidden = true; // son Markdown se modifie dans le tableau
  hideOutline();
  const surface = el("div", { class: "kanban-page" });
  content.replaceChildren(editableTitle(workspace, page), surface);
  attachKanban({ container: surface, workspace, pageId: page.id, api, login: $("session-login").textContent })
    .then((board) => {
      // Changé ailleurs (une IA, un autre onglet, Obsidian) : le tableau se met à jour, ses colonnes comme ses cartes.
      tree.watch(workspace, (changed) => (changed === page.id || changed.startsWith(`${page.id}/`)) && relire(board.refresh), () => relire(board.refresh));
    })
    .catch((error) => renderError(error.message));
}

// Relire un écran changé ailleurs (une IA, un autre onglet, Obsidian). Si sa page vient d'être supprimée (404), la navigation
// prend le relais et ce n'est pas une erreur ; toute autre erreur est dite.
const relire = (refresh) => Promise.resolve(refresh()).catch((error) => error.status === 404 || notify(error.message, "error"));

// Un CRM (ses personnes) ou la fiche d'une personne : son titre, puis l'écran du CRM (crm.js) à la place des blocs.
// concerns(page changée) : ce changement la concerne-t-elle ? (un CRM suit aussi ses personnes).
function renderCrmPage(workspace, page, attach, concerns) {
  editButton.hidden = Boolean(page.crm); // un CRM n'a pas de texte ; une personne se modifie aussi en Markdown
  hideOutline();
  const surface = el("div", { class: "crm-page" });
  content.replaceChildren(editableTitle(workspace, page), surface);
  attach({ container: surface, workspace, pageId: page.id, api })
    .then((screen) => {
      // Changé ailleurs (une IA, un autre onglet, Obsidian) : l'écran se met à jour.
      tree.watch(workspace, (changed) => concerns(changed) && relire(screen.refresh), () => relire(screen.refresh));
    })
    .catch((error) => renderError(error.message));
}

async function checkForNewVersion(workspace, page) {
  if (!content.isConnected || location.hash !== pageHref(workspace, page.id)) return;
  let latest;
  try {
    latest = await api(pageUrl(workspace, "pages", page.id));
  } catch {
    return; // page supprimée, connexion perdue… : la prochaine navigation le dira
  }
  if (latest.version === currentVersion(page)) return; // c'est notre propre enregistrement, déjà affiché
  // Un éditeur ouvert, même sans modification, n'est pas refermé sous les yeux de la personne.
  if (isSourceEditorOpen() || hasUnsavedChanges() || hasUnsavedBlock() || document.querySelector(".block-editing")) {
    showChangedBanner();
  } else {
    route();
  }
}

// Version affichée : celle de la dernière page dessinée (elle avance avec nos propres enregistrements).
let shownVersion = null;
function currentVersion(page) {
  return shownVersion ?? page.version;
}

function showChangedBanner() {
  if (document.querySelector(".page-changed")) return;
  const banner = el("div", { class: "page-changed", role: "status" }, [
    "Cette page a été modifiée ailleurs. ",
    el("button", { type: "button", onclick: () => route() }, ["Recharger"]),
  ]);
  content.before(banner); // hors du contenu : il reste quand la saisie se ferme et que la page se redessine
}

// Page importée d'un PDF : tant que la transcription n'est pas prête (le serveur le dit), la page se relit d'elle-même
// (jamais pendant une modification).
let transcriptTimer = null;

function watchPendingTranscript(workspace, page) {
  clearTimeout(transcriptTimer);
  if (!page.transcript_pending) return;
  const hash = location.hash;
  transcriptTimer = setTimeout(async () => {
    if (location.hash !== hash || hasUnsavedChanges() || hasUnsavedBlock() || document.querySelector(".block-editing")) {
      return watchPendingTranscript(workspace, page);
    }
    route();
  }, 3000);
}

// Titre modifiable sur place : Entrée ou sortie du champ enregistre, Échap annule.
function editableTitle(workspace, page) {
  const title = el("h1", { class: "page-title", contenteditable: "plaintext-only", spellcheck: "false", "aria-label": "Titre de la page" }, [page.title]);
  let cancelled = false;
  title.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      title.blur();
    } else if (event.key === "Escape") {
      cancelled = true;
      title.blur();
    }
  });
  title.addEventListener("blur", async () => {
    const value = title.textContent.trim();
    if (cancelled || value === page.title) {
      cancelled = false;
      title.textContent = page.title;
      return;
    }
      const rename = (version) => api(pageUrl(workspace, "title", page.id), {
      method: "PUT",
      body: { title: value, version },
    });
    try {
      try {
        await rename(page.version);
      } catch (error) {
        if (error.status !== 409) throw error;
        // La page a changé ailleurs entre-temps : le titre saisi est enregistré sur sa nouvelle version.
        await rename((await api(pageUrl(workspace, "pages", page.id))).version);
      }
      notify("Titre enregistré.");
      route();
    } catch (error) {
      title.textContent = page.title;
      notify(error.message, "error");
    }
  });
  return title;
}

// --- Navigation ---

// Quitter une page en cours de modification demande confirmation.
let currentHash = location.hash;

function guardNavigation() {
  if (location.hash === currentHash) return true;
  if ((hasUnsavedChanges() || hasUnsavedBlock()) && !confirm("Abandonner les modifications non enregistrées ?")) {
    history.pushState(null, "", currentHash);
    return false;
  }
  closeSourceEditor();
  currentHash = location.hash;
  return true;
}

window.addEventListener("beforeunload", (event) => {
  if (hasUnsavedChanges() || hasUnsavedBlock()) event.preventDefault();
});

// Les vues du workspace entier, sans page ouverte : la corbeille, « Ma journée ».
const WORKSPACE_VIEWS = { [TRASH]: renderTrash, [DAY]: renderDay };

function showWorkspaceView(workspaces, workspace, view) {
  const main = workspaces.find((w) => w.name === workspace)?.main_page ?? "";
  setSearchWorkspace(workspace);
  sidebar.renderSwitcher(workspaces, workspace);
  tree.renderTree(workspace, main, "");
  return view(api, workspace);
}

async function route() {
  currentHash = location.hash;
  content.classList.remove("wide");
  document.querySelector(".page-changed")?.remove(); // la page affichée sera la dernière version
  sidebar.closeMenus();
  sidebar.setSidebarOpen(false);
  const [workspace, ...rest] = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  try {
    const workspaces = await api("/workspaces");
    document.body.classList.remove("offline");
    offline.saveWorkspaces(workspaces).catch(() => {}); // pour en changer sans réseau
    await loadConfig(api); // couleurs, types de callout : donnés par le serveur
    if (!workspace) {
      if (!workspaces.length) return renderError("Aucun workspace.");
      return location.replace(pageHref(workspaces[0].name, workspaces[0].main_page));
    }
    if (!rest.length) {
      const ws = await api(workspaceUrl(workspace));
      return location.replace(pageHref(ws.name, ws.main_page));
    }
    trashLink.href = `#/${encodeURIComponent(workspace)}/${TRASH}`;
    dayLink.href = `#/${encodeURIComponent(workspace)}/${DAY}`;
    offlineUi.showOfflineList(workspace);
    if (rest[0] === OFFLINE) {
      const main = workspaces.find((w) => w.name === workspace)?.main_page ?? "";
      setSearchWorkspace(workspace);
      sidebar.renderSwitcher(workspaces, workspace);
      tree.renderTree(workspace, main, rest.slice(1).join("/"));
      return await offlineUi.showCopy(workspace, rest.slice(1).join("/"), true);
    }
    if (rest.length === 1 && WORKSPACE_VIEWS[rest[0]]) return await showWorkspaceView(workspaces, workspace, WORKSPACE_VIEWS[rest[0]]);
    const pageId = rest.join("/");
    const main = workspaces.find((w) => w.name === workspace)?.main_page ?? rest[0];
    // L'arborescence n'est pas attendue : la page s'affiche, la barre latérale suit quand ses branches arrivent.
    tree.openPathTo(workspace, pageId);
    tree.renderTree(workspace, main, pageId);
    const shown = currentHash;
    const page = await api(pageUrl(workspace, "pages", rest.join("/")));
    if (currentHash !== shown) return; // on est allé ailleurs entre-temps : cette page n'est plus à afficher
    setSearchWorkspace(workspace);
    clearSearch();
    sidebar.renderSwitcher(workspaces, workspace);
    renderPage(workspace, page, { id: main });
  } catch (error) {
    if (isNetworkError(error)) return offlineUi.routeOffline(workspace, rest);
    if (error.status !== 401) renderError(error.message);
  }
}

initSearch(api);
onSessionExpired(showLogin);
showSessionLogin();
window.addEventListener("hashchange", () => guardNavigation() && route());
// À l'ouverture du wiki, avec réseau : les pages hors connexion sont mises à jour, sans rien dire.
route().then(() => document.body.classList.contains("offline") || offlineUi.updateOfflinePages({ quiet: true }));

// Le wiki s'ouvre sans réseau (sw.js garde l'interface). Les navigateurs ne le permettent qu'en HTTPS.
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});

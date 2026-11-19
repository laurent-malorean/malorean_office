// Front de lecture : client de l'API, sans étape de build.
// Routes : #/  →  premier workspace ; #/<workspace>  →  sa page principale ; #/<workspace>/<page>  →  page.

import { createApi, pageUrl, workspaceUrl } from "./api-client.js";
import { $, el, pageHref } from "./dom.js";
import { renderBlocks } from "./render.js";
import { clearSearch, initSearch, setSearchWorkspace } from "./search.js";
import { attachBlockEditor, hasUnsavedBlock } from "./block-editor.js";
import { notify } from "./notify.js";
import { confirmDialog } from "./confirm.js";
import { attachMindMap } from "./mindmap.js";
import { attachKanban } from "./kanban.js";
import { attachCrm, attachCrmCompany, attachCrmPerson } from "./crm.js";
import { renderProperties } from "./properties.js";
import { onSessionExpired, watchWorkspace } from "./live.js";
import { loadConfig } from "./config.js";
import { closeSourceEditor, hasUnsavedChanges, isSourceEditorOpen, openSourceEditor } from "./source-editor.js";
import { offlinePages } from "./offline-pages.js";
import { deviceStore } from "./offline-db.js";
import { OFFLINE, renderCopy, renderNotAvailable, renderOfflineList } from "./offline-view.js";

const content = $("content");
const breadcrumb = $("breadcrumb");
const sidebar = $("sidebar");
const backdrop = $("backdrop");
const tree = $("tree");
const workspaceButton = $("workspace-button");
const workspaceMenu = $("workspace-menu");

// Le client du serveur (api-client.js) ; une session absente ou expirée : on demande de se connecter, puis on
// reprend où on en était.
const api = createApi({ onUnauthorized: () => showLogin() });

// Les pages gardées sur l'appareil pour les lire sans réseau (offline-pages.js).
const offline = offlinePages(deviceStore);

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
  await offline.clear().catch(() => {}); // les pages gardées ne restent pas lisibles sur l'appareil
  content.replaceChildren();
  offlineList.replaceChildren();
  showLogin();
});

async function showSessionLogin() {
  try {
    $("session-login").textContent = (await api("/session")).login;
  } catch {
    /* pas connecté : l'écran de connexion est déjà affiché */
  }
}

// --- Arborescence de la barre latérale ---
// Seulement les pages qui ont des sous-pages, une branche à la fois : déplier une page ne demande que sa branche, et
// ouvrir une page déplie le chemin qui y mène (ses branches sont relues à chaque page). Rien n'est gardé d'une
// visite à l'autre : les branches reçues et celles dépliées ou repliées à la main ne durent que le temps de la visite.

const branches = new Map(); // « workspace:page » → la branche reçue
const asked = new Set(); // « workspace:page » des branches demandées, pas encore reçues
const toggled = new Map(); // « workspace:page » → dépliée (true) ou repliée (false) à la main pendant la visite
let shownTree = null; // { workspace, mainId, currentId } : l'arborescence affichée

function load(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(`wiki.${key}`)) ?? fallback;
  } catch {
    return fallback;
  }
}

function save(key, value) {
  try {
    localStorage.setItem(`wiki.${key}`, JSON.stringify(value));
  } catch {
    /* stockage indisponible : on garde l'état en mémoire */
  }
}

function branchKey(workspace, pageId) {
  return `${workspace}:${pageId}`;
}

// Demande une branche (refresh : même déjà reçue, pour la relire) ; l'arbre se redessine quand elle arrive.
function askBranch(workspace, pageId, refresh = false) {
  const key = branchKey(workspace, pageId);
  if (asked.has(key) || (branches.has(key) && !refresh)) return;
  asked.add(key);
  api(pageUrl(workspace, "branch", pageId))
    .then((branch) => branches.set(key, branch))
    .catch((error) => (branches.delete(key), error.status !== 404 && notify(error.message, "error")))
    .finally(() => {
      asked.delete(key);
      if (shownTree?.workspace === workspace) drawTree();
    });
}

// Une page changée ailleurs (créée, déplacée, supprimée…) : les branches de son chemin sont relues.
function treeChanged(workspace, pageId) {
  for (const id of pathTo(pageId)) if (branches.has(branchKey(workspace, id))) askBranch(workspace, id, true);
}

// Les pages du chemin de la page affichée, de la page principale à elle.
function pathTo(pageId) {
  const parts = pageId ? pageId.split("/") : [];
  return parts.map((_, i) => parts.slice(0, i + 1).join("/"));
}

// Aller sur une page déplie son chemin, même s'il avait été replié à la main.
function openPathTo(workspace, pageId) {
  for (const id of pathTo(pageId)) if (toggled.get(branchKey(workspace, id)) === false) toggled.delete(branchKey(workspace, id));
}

// Montre l'arborescence d'une page : tout de suite avec les branches déjà reçues, puis à jour quand celles de son
// chemin, relues, arrivent.
function renderTree(workspace, mainId, currentId) {
  shownTree = { workspace, mainId, currentId };
  for (const id of [mainId, ...pathTo(currentId)]) askBranch(workspace, id, true);
  drawTree();
}

function drawTree() {
  const { workspace, mainId, currentId } = shownTree;
  const path = pathTo(currentId);
  const isOpen = (id) => toggled.get(branchKey(workspace, id)) ?? (id === mainId || path.includes(id));
  const main = branches.get(branchKey(workspace, mainId));
  if (!main) return; // pas encore reçue : l'arbre précédent reste affiché
  const nodeOf = (item) => {
    const branch = branches.get(branchKey(workspace, item.id));
    const open = item.has_children && isOpen(item.id);
    if (open && !branch) askBranch(workspace, item.id);
    return { ...item, open, children: open && branch ? branch.children.map(nodeOf) : [] };
  };
  const root = nodeOf({ id: main.id, title: main.title, has_children: main.children.length > 0 });

  // La page affichée, ou, si elle n'a pas de sous-pages, la page de l'arbre qui la contient.
  const shown = new Set();
  const collect = (node) => (shown.add(node.id), node.children.forEach(collect));
  collect(root);
  const here = [...path].reverse().find((id) => shown.has(id));

  const renderNode = (node, depth) => {
    const row = el("div", { class: `tree-row${node.id === here ? " current" : ""}`, style: `padding-left:${depth * 14}px` }, [
      node.has_children
        ? el(
            "button",
            {
              class: "toggle",
              type: "button",
              "aria-expanded": String(node.open),
              "aria-label": `${node.open ? "Replier" : "Déplier"} ${node.title}`,
              onclick: () => {
                toggled.set(branchKey(workspace, node.id), !node.open);
                drawTree();
              },
            },
            ["▶"],
          )
        : el("span", { class: "toggle-spacer" }),
      el("a", { class: "tree-link", href: pageHref(workspace, node.id), title: node.title }, [node.title]),
    ]);
    const items = [row];
    if (node.open) items.push(el("ul", {}, node.children.map((child) => renderNode(child, depth + 1))));
    return el("li", {}, items);
  };

  tree.replaceChildren(el("ul", {}, [renderNode(root, 0)]));
}

// Les mises à jour en direct d'une page affichée, et de l'arborescence.
function watch(workspace, onPageChanged, onVisible) {
  watchWorkspace(
    workspace,
    (changed) => (treeChanged(workspace, changed), onPageChanged(changed)),
    () => {
      // Des pages ont pu changer pendant que l'onglet était caché : les branches affichées sont relues.
      for (const key of [...branches.keys()]) if (key.startsWith(`${workspace}:`)) askBranch(workspace, key.slice(workspace.length + 1), true);
      onVisible();
    },
  );
}

function renderSwitcher(workspaces, current) {
  $("workspace-initial").textContent = current.charAt(0);
  $("workspace-name").textContent = current;
  $("sidebar-title").textContent = current;
  workspaceMenu.replaceChildren(
    ...workspaces.map((w) =>
      el("li", { role: "none" }, [
        el("a", { role: "menuitem", href: pageHref(w.name, w.main_page) }, [
          el("span", { class: "workspace-initial" }, [w.name.charAt(0)]),
          w.name,
          ...(w.name === current ? [el("span", { class: "check" }, ["✓"])] : []),
        ]),
      ]),
    ),
    el("li", { role: "separator", class: "menu-sep" }),
    newWorkspaceItem(),
  );
}

// Création d'un workspace depuis le sélecteur : le nom saisi devient le titre de sa page principale.
function newWorkspaceItem() {
  const item = el("li", { role: "none", class: "menu-new" });
  const showButton = () =>
    item.replaceChildren(
      el("a", { role: "menuitem", href: "#", class: "menu-action", onclick: (event) => (event.preventDefault(), event.stopPropagation(), showForm()) }, [
        el("span", { class: "workspace-initial add" }, ["+"]),
        "Nouveau workspace",
      ]),
    );
  const showForm = () => {
    const input = el("input", { class: "menu-input", type: "text", placeholder: "Nom du workspace", "aria-label": "Nom du nouveau workspace" });
    const message = el("p", { class: "menu-error", role: "alert" });
    const form = el("form", { class: "menu-form" }, [input, el("button", { type: "submit", class: "button primary" }, ["Créer"]), message]);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const workspace = await api("/workspaces", { method: "POST", body: { name: input.value } });
        setMenuOpen(false);
        notify(`Workspace « ${input.value.trim()} » créé.`);
        location.hash = pageHref(workspace.name, workspace.main_page);
      } catch (error) {
        message.textContent = error.message;
      }
    });
    input.addEventListener("keydown", (event) => event.key === "Escape" && (event.stopPropagation(), showButton()));
    item.replaceChildren(form);
    input.focus();
  };
  showButton();
  return item;
}

function setMenuOpen(open) {
  workspaceMenu.hidden = !open;
  workspaceButton.setAttribute("aria-expanded", String(open));
}

function setSidebarOpen(open) {
  sidebar.classList.toggle("open", open);
  backdrop.hidden = !open;
}

// Grand écran : le menu de gauche se replie (☰ pour le rouvrir) ; le choix est retenu d'une visite à l'autre.
const COLLAPSED_KEY = "wiki.menu.replie";
const smallScreen = window.matchMedia("(max-width: 760px)");

function setSidebarCollapsed(collapsed) {
  document.querySelector(".layout").classList.toggle("sidebar-collapsed", collapsed);
  try {
    localStorage.setItem(COLLAPSED_KEY, collapsed ? "oui" : "non");
  } catch {
    /* préférence de confort : sans stockage, elle vaut le temps de la visite */
  }
}

try {
  if (localStorage.getItem(COLLAPSED_KEY) === "oui") setSidebarCollapsed(true);
} catch {
  /* menu déplié par défaut */
}
$("collapse-button").addEventListener("click", () => setSidebarCollapsed(true));

workspaceButton.addEventListener("click", (event) => {
  event.stopPropagation();
  setMenuOpen(workspaceMenu.hidden);
});
document.addEventListener("click", (event) => {
  if (!event.target.closest(".workspace-menu, .outline")) closeMenus();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeMenus();
    setSidebarOpen(false);
  }
});
$("menu-button").addEventListener("click", () => (smallScreen.matches ? setSidebarOpen(true) : setSidebarCollapsed(false)));
backdrop.addEventListener("click", () => setSidebarOpen(false));

// --- Contenu ---

// Fil d'Ariane : un clic sur un élément mène directement à sa page.
function renderBreadcrumb(workspace, items) {
  breadcrumb.replaceChildren(
    ...items.flatMap((item, i) => {
      const node =
        i === items.length - 1
          ? el("span", { class: "crumb current" }, [item.title])
          : el("a", { class: "crumb", href: pageHref(workspace, item.id) }, [item.title]);
      return i === 0 ? [node] : [el("span", { class: "sep" }, ["/"]), node];
    }),
  );
}

function closeMenus() {
  setMenuOpen(false);
  historyList.hidden = true;
  movePicker.hidden = true;
  if (outlineIsOverlay()) setOutlineOpen(false);
}

const editButton = $("edit-button");
const historyButton = $("history-button");
const moveButton = $("move-button");
const downloadLink = $("download-link");
const movePicker = $("move-picker");
const historyList = $("history-list");
const deleteButton = $("delete-button");
const trashLink = $("trash-link");
const offlineButton = $("offline-button");
const offlineList = $("offline-list");

// Les boutons d'une page qu'on peut modifier : cachés sur une copie hors connexion, une erreur, la corbeille.
function hidePageButtons() {
  for (const button of [editButton, deleteButton, historyButton, moveButton, downloadLink, offlineButton]) button.hidden = true;
}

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
  editButton.hidden = false;
  historyButton.hidden = false;
  downloadLink.hidden = false;
  downloadLink.href = `/api${pageUrl(workspace, "download", page.id)}`;
  moveButton.hidden = page.id === root.id; // la page principale ne se déplace pas
  moveButton.onclick = (event) => {
    event.stopPropagation();
    if (movePicker.hidden) openMovePicker(workspace, page, root);
    else movePicker.hidden = true;
  };
  historyButton.onclick = (event) => {
    event.stopPropagation();
    if (historyList.hidden) openHistory(workspace, page, root);
    else historyList.hidden = true;
  };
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
      .then(() => {
        outline.hidden = true;
        outlineButton.hidden = true;
      })
      .catch((error) => renderError(error.message));
  renderBreadcrumb(workspace, page.breadcrumb);
  showOfflineButton(workspace, page, root);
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
  watch(workspace, (changed) => changed === page.id && check(), check);
}

// Une carte mentale : son titre, puis l'éditeur de carte (module à part) à la place des blocs.
function renderMindMapPage(workspace, page) {
  editButton.hidden = true; // son Markdown se modifie dans l'éditeur de carte
  outline.hidden = true;
  outlineButton.hidden = true;
  const surface = el("div", { class: "mindmap-page" });
  content.replaceChildren(editableTitle(workspace, page), surface);
  attachMindMap({ container: surface, workspace, pageId: page.id, api })
    .then((mindmap) => {
      // Changée ailleurs (une IA, un autre onglet, Obsidian) : la carte se met à jour.
      watch(workspace, (changed) => changed === page.id && mindmap.refresh(), () => mindmap.refresh());
    })
    .catch((error) => renderError(error.message));
}

// Un tableau Kanban : son titre, puis le tableau (module à part) à la place des blocs.
function renderKanbanPage(workspace, page) {
  editButton.hidden = true; // son Markdown se modifie dans le tableau
  outline.hidden = true;
  outlineButton.hidden = true;
  const surface = el("div", { class: "kanban-page" });
  content.replaceChildren(editableTitle(workspace, page), surface);
  attachKanban({ container: surface, workspace, pageId: page.id, api, login: $("session-login").textContent })
    .then((board) => {
      // Changé ailleurs (une IA, un autre onglet, Obsidian) : le tableau se met à jour.
      watch(workspace, (changed) => changed === page.id && board.refresh(), () => board.refresh());
    })
    .catch((error) => renderError(error.message));
}

// Un CRM (ses personnes) ou la fiche d'une personne : son titre, puis l'écran du CRM (crm.js) à la place des blocs.
// concerns(page changée) : ce changement la concerne-t-elle ? (un CRM suit aussi ses personnes).
function renderCrmPage(workspace, page, attach, concerns) {
  editButton.hidden = Boolean(page.crm); // un CRM n'a pas de texte ; une personne se modifie aussi en Markdown
  outline.hidden = true;
  outlineButton.hidden = true;
  const surface = el("div", { class: "crm-page" });
  content.replaceChildren(editableTitle(workspace, page), surface);
  attach({ container: surface, workspace, pageId: page.id, api })
    .then((screen) => {
      // Changé ailleurs (une IA, un autre onglet, Obsidian) : l'écran se met à jour.
      watch(workspace, (changed) => concerns(changed) && screen.refresh(), () => screen.refresh());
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

// --- Déplacer la page sous une autre page ---

function openMovePicker(workspace, page, root) {
  const input = movePicker.querySelector("input");
  const options = movePicker.querySelector(".move-options");
  const parentId = page.id.split("/").slice(0, -1).join("/");
  // Ni la page elle-même, ni ses sous-pages, ni sa page parente actuelle (rien ne changerait).
  const allowed = (p) => p.id !== page.id && !p.id.startsWith(`${page.id}/`) && p.id !== parentId;
  let asked = 0; // seule la réponse à la dernière saisie est affichée
  const move = async (destination) => {
    movePicker.hidden = true;
    try {
      const moved = await api(pageUrl(workspace, "move", page.id), {
        method: "POST",
        body: { parent: destination.id },
      });
      notify(`« ${moved.title} » est rangée sous « ${destination.title} ».`);
      location.hash = pageHref(workspace, moved.id);
    } catch (error) {
      notify(error.message, "error");
    }
  };
  const show = async () => {
    const ask = ++asked;
    let found;
    try {
      found = await api(workspaceUrl(workspace, `find?q=${encodeURIComponent(input.value)}&limit=40`));
    } catch (error) {
      return notify(error.message, "error");
    }
    if (ask !== asked) return;
    found = found.filter(allowed).slice(0, 30);
    options.replaceChildren(
      ...(found.length
        ? found.map((p) =>
            el("button", { type: "button", role: "option", class: "move-option", onclick: () => move(p) }, [
              el("span", { class: "move-title" }, [p.title]),
              ...(p.path ? [el("span", { class: "move-path" }, [p.path])] : []),
            ]),
          )
        : [el("div", { class: "history-empty" }, ["Aucune page."])]),
    );
  };
  input.value = "";
  input.oninput = show;
  input.onkeydown = (event) => {
    if (event.key === "Escape") movePicker.hidden = true;
    if (event.key === "Enter") options.querySelector(".move-option")?.click();
  };
  movePicker.onclick = (event) => event.stopPropagation();
  show();
  movePicker.hidden = false;
  input.focus();
}

// --- Historique : les versions de la page, en ouvrir une, la restaurer ---

const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" });

async function openHistory(workspace, page, root) {
  historyList.replaceChildren(el("div", { class: "history-empty" }, ["Chargement…"]));
  historyList.hidden = false;
  try {
    const versions = await api(pageUrl(workspace, "history", page.id));
    historyList.replaceChildren(
      ...(versions.length
        ? versions.map((version) =>
            el("button", { type: "button", role: "menuitem", class: "history-item", onclick: () => showOldVersion(workspace, page, root, version) }, [
              el("span", { class: "history-date" }, [dateFormat.format(new Date(version.date))]),
              el("span", { class: "history-author" }, [version.author]),
              el("span", { class: "history-message" }, [version.message]),
            ]),
          )
        : [el("div", { class: "history-empty" }, ["Aucune version enregistrée pour l'instant."])]),
    );
  } catch (error) {
    historyList.replaceChildren(el("div", { class: "history-empty" }, [error.message]));
  }
}

async function showOldVersion(workspace, page, root, version) {
  historyList.hidden = true;
  movePicker.hidden = true;
  let old;
  try {
    old = await api(pageUrl(workspace, `versions/${version.id}`, page.id));
  } catch (error) {
    notify(error.message, "error");
    return;
  }
  const restore = async () => {
    try {
      await api(pageUrl(workspace, `versions/${version.id}/restore`, page.id), { method: "POST", body: { version: page.version } });
      notify("Version restaurée.");
    } catch (error) {
      notify(error.message, "error");
    }
    route();
  };
  editButton.hidden = true;
  content.replaceChildren(
    el("div", { class: "old-version-banner", role: "status" }, [
      el("span", {}, [`Version du ${dateFormat.format(new Date(version.date))}, par ${version.author}.`]),
      el("button", { type: "button", onclick: restore }, ["Restaurer cette version"]),
      el("button", { type: "button", onclick: () => route() }, ["Revenir à la page actuelle"]),
    ]),
    el("h1", { class: "page-title" }, [old.title]),
    el("div", { class: "blocks old-version" }, renderBlocks(old.blocks, { workspace, page })),
  );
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

// --- Table des matières : tous les titres de la page, toujours dépliés ---

const outline = $("outline");
const outlineList = $("outline-list");
const outlineButton = $("outline-button");
let outlineHeadings = [];

function renderOutline() {
  outlineHeadings = [...content.querySelectorAll(".block-heading")];
  outlineHeadings.forEach((heading, i) => (heading.id = `titre-${i + 1}`));
  const empty = outlineHeadings.length === 0;
  outline.hidden = empty;
  outlineButton.hidden = empty;
  setOutlineOpen(!outlineIsOverlay() && load("outline", false));
  const minLevel = Math.min(...outlineHeadings.map(levelOf));
  outlineList.replaceChildren(
    ...outlineHeadings.map((heading) =>
      el(
        "a",
        {
          href: `#${heading.id}`,
          style: `padding-left:${8 + (levelOf(heading) - minLevel) * 14}px`,
          title: heading.textContent,
          onclick: (event) => {
            event.preventDefault(); // le hash sert à la navigation entre pages
            heading.scrollIntoView({ behavior: "smooth", block: "start" });
            if (outlineIsOverlay()) setOutlineOpen(false);
          },
        },
        [heading.textContent],
      ),
    ),
  );
  highlightOutline();
}

function levelOf(heading) {
  return Number(heading.className.match(/level-(\d)/)[1]);
}

// Le titre actif est le dernier passé sous la barre du haut.
function highlightOutline() {
  let active = -1;
  outlineHeadings.forEach((heading, i) => {
    if (heading.getBoundingClientRect().top <= 80) active = i;
  });
  [...outlineList.children].forEach((link, i) => link.classList.toggle("active", i === active));
}

// Fermée par défaut. Sur grand écran, le choix est mémorisé dans ce navigateur.
function setOutlineOpen(open) {
  outline.classList.toggle("open", open);
  outlineButton.setAttribute("aria-expanded", String(open));
  if (open) highlightOutline();
}

function outlineIsOverlay() {
  return window.matchMedia("(max-width: 1100px)").matches;
}

let scrollPending = false;
window.addEventListener("scroll", () => {
  if (scrollPending) return;
  scrollPending = true;
  requestAnimationFrame(() => {
    scrollPending = false;
    highlightOutline();
  });
});
outlineButton.addEventListener("click", (event) => {
  event.stopPropagation();
  const open = !outline.classList.contains("open");
  setOutlineOpen(open);
  if (!outlineIsOverlay()) save("outline", open);
});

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

function renderError(message) {
  breadcrumb.replaceChildren();
  hidePageButtons();
  content.replaceChildren(el("h1", {}, ["Erreur"]), el("p", { class: "error" }, [message]), el("p", {}, [el("a", { href: "#/" }, ["Retour à l'accueil"])]));
}

// --- Corbeille ---

const TRASH = ":corbeille";

async function renderTrash(workspace) {
  const entries = await api(workspaceUrl(workspace, `trash`));
  document.title = "Corbeille";
  hidePageButtons();
  outline.hidden = true;
  outlineButton.hidden = true;
  trashLink.classList.add("current");
  breadcrumb.replaceChildren(el("span", { class: "crumb current" }, ["Corbeille"]));
  const restore = async (entry) => {
    try {
      const page = await api(workspaceUrl(workspace, `trash/${encodeURIComponent(entry.id)}/restore`), { method: "POST" });
      const moved = page.id !== entry.original;
      notify(moved ? `« ${page.title} » restaurée sous la page principale (sa page parente est absente).` : `« ${page.title} » restaurée.`);
      location.hash = pageHref(workspace, page.id);
    } catch (error) {
      notify(error.message, "error");
    }
  };
  // Suppression définitive, après confirmation ; puis la corbeille est réaffichée.
  const purge = async (chosen) => {
    const ok = await confirmDialog({
      title: "Supprimer définitivement ?",
      message:
        chosen.length === 1
          ? `« ${chosen[0].title} » sera supprimée définitivement, avec ${chosen[0].pages > 1 ? "ses pages enfants et " : ""}ses pièces jointes. Cette action est irréversible.`
          : `${chosen.length} pages seront supprimées définitivement, avec leurs pages enfants et leurs pièces jointes. Cette action est irréversible.`,
      confirm: "Supprimer définitivement",
    });
    if (!ok) return;
    try {
      await api(workspaceUrl(workspace, `trash/purge`), { method: "POST", body: { ids: chosen.map((e) => e.id) } });
      notify(chosen.length === 1 ? `« ${chosen[0].title} » est supprimée définitivement.` : `${chosen.length} pages supprimées définitivement.`);
    } catch (error) {
      notify(error.message, "error");
    }
    await renderTrash(workspace);
  };

  // Sélection : une case par page, et une case « Tout sélectionner ».
  const selected = new Set();
  const boxes = new Map();
  const selectAll = el("input", { type: "checkbox", class: "trash-select-all", "aria-label": "Tout sélectionner" });
  const bulkDelete = el("button", { type: "button", class: "button danger trash-bulk-delete", disabled: true }, ["Supprimer la sélection"]);
  const refreshSelection = () => {
    bulkDelete.disabled = selected.size === 0;
    bulkDelete.textContent = selected.size ? `Supprimer la sélection (${selected.size})` : "Supprimer la sélection";
    selectAll.checked = selected.size > 0 && selected.size === entries.length;
    selectAll.indeterminate = selected.size > 0 && selected.size < entries.length;
  };
  selectAll.addEventListener("change", () => {
    for (const [entry, box] of boxes) {
      box.checked = selectAll.checked;
      if (selectAll.checked) selected.add(entry);
      else selected.delete(entry);
    }
    refreshSelection();
  });
  bulkDelete.addEventListener("click", () => purge([...selected]));

  content.replaceChildren(
    el("h1", {}, ["Corbeille"]),
    el("p", { class: "trash-intro" }, ["Les pages supprimées restent ici avec leurs pages enfants. Restaurer une page la remet à sa place, ou sous la page principale si sa page parente n'existe plus. Supprimer une page l'efface définitivement."]),
    ...(entries.length
      ? [el("div", { class: "trash-toolbar" }, [el("label", { class: "trash-select" }, [selectAll, "Tout sélectionner"]), bulkDelete])]
      : []),
    entries.length
      ? el(
          "ul",
          { class: "trash-list" },
          entries.map((entry) => {
            const box = el("input", { type: "checkbox", "aria-label": `Sélectionner ${entry.title}` });
            box.addEventListener("change", () => {
              if (box.checked) selected.add(entry);
              else selected.delete(entry);
              refreshSelection();
            });
            boxes.set(entry, box);
            return el("li", { class: "trash-item" }, [
              box,
              el("div", { class: "trash-info" }, [
                el("div", { class: "trash-title" }, [entry.title]),
                el("div", { class: "trash-meta" }, [
                  `Supprimée le ${new Date(entry.deleted_at).toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" })}`,
                  entry.pages > 1 ? ` · avec ${entry.pages - 1} page${entry.pages > 2 ? "s" : ""} enfant${entry.pages > 2 ? "s" : ""}` : "",
                  ` · était : ${entry.original}`,
                ]),
              ]),
              el("button", { type: "button", class: "button trash-restore", onclick: () => restore(entry) }, ["Restaurer"]),
              el("button", { type: "button", class: "button danger trash-delete", onclick: () => purge([entry]) }, ["Supprimer"]),
            ]);
          }),
        )
      : el("p", { class: "empty" }, ["La corbeille est vide."]),
  );
}

// --- Hors connexion : pages gardées sur l'appareil, lues sans réseau en lecture seule ---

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
  outline.hidden = true;
  outlineButton.hidden = true;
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
  tree.replaceChildren();
  showOfflineList(ws.name);
  await showCopy(ws.name, path.length ? path.join("/") : ws.main_page, false);
}

// Sans réseau, fetch échoue sans réponse du serveur (pas de code HTTP).
const isNetworkError = (error) => error?.status === undefined;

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

async function route() {
  currentHash = location.hash;
  content.classList.remove("wide");
  document.querySelector(".page-changed")?.remove(); // la page affichée sera la dernière version
  closeMenus();
  setSidebarOpen(false);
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
    showOfflineList(workspace);
    if (rest[0] === OFFLINE) {
      const main = workspaces.find((w) => w.name === workspace)?.main_page ?? "";
      setSearchWorkspace(workspace);
      renderSwitcher(workspaces, workspace);
      renderTree(workspace, main, rest.slice(1).join("/"));
      return await showCopy(workspace, rest.slice(1).join("/"), true);
    }
    if (rest.length === 1 && rest[0] === TRASH) {
      const main = workspaces.find((w) => w.name === workspace)?.main_page ?? "";
      setSearchWorkspace(workspace);
      renderSwitcher(workspaces, workspace);
      renderTree(workspace, main, "");
      return await renderTrash(workspace);
    }
    const pageId = rest.join("/");
    const main = workspaces.find((w) => w.name === workspace)?.main_page ?? rest[0];
    // L'arborescence n'est pas attendue : la page s'affiche, la barre latérale suit quand ses branches arrivent.
    openPathTo(workspace, pageId);
    renderTree(workspace, main, pageId);
    const shown = currentHash;
    const page = await api(pageUrl(workspace, "pages", rest.join("/")));
    if (currentHash !== shown) return; // on est allé ailleurs entre-temps : cette page n'est plus à afficher
    setSearchWorkspace(workspace);
    clearSearch();
    renderSwitcher(workspaces, workspace);
    renderPage(workspace, page, { id: main });
  } catch (error) {
    if (isNetworkError(error)) return routeOffline(workspace, rest);
    if (error.status !== 401) renderError(error.message);
  }
}

initSearch(api);
onSessionExpired(showLogin);
showSessionLogin();
window.addEventListener("hashchange", () => guardNavigation() && route());
// À l'ouverture du wiki, avec réseau : les pages hors connexion sont mises à jour, sans rien dire.
route().then(() => document.body.classList.contains("offline") || updateOfflinePages({ quiet: true }));

// Le wiki s'ouvre sans réseau (sw.js garde l'interface). Les navigateurs ne le permettent qu'en HTTPS.
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});

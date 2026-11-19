// La barre latérale : le sélecteur de workspace (et sa création), son ouverture sur petit écran, son repli sur grand écran.

import { $, el, pageHref } from "./dom.js";
import { notify } from "./notify.js";

// closeOthers : ferme ce qui est ouvert ailleurs dans la page (historique, déplacement, table des matières).
export function createSidebar({ api, closeOthers }) {
  const sidebar = $("sidebar");
  const backdrop = $("backdrop");
  const workspaceButton = $("workspace-button");
  const workspaceMenu = $("workspace-menu");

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

  function closeMenus() {
    setMenuOpen(false);
    closeOthers();
  }

  return { renderSwitcher, setSidebarOpen, closeMenus };
}

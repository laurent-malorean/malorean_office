// Front de lecture : client de l'API, sans étape de build.
// Routes : #/  →  premier workspace ; #/<workspace>  →  sa page principale ; #/<workspace>/<page>  →  page.

const $ = (id) => document.getElementById(id);
const content = $("content");
const breadcrumb = $("breadcrumb");
const sidebar = $("sidebar");
const backdrop = $("backdrop");
const tree = $("tree");
const workspaceButton = $("workspace-button");
const workspaceMenu = $("workspace-menu");

// Rendu des mises en forme en ligne : une marque = une balise.
const markTags = { bold: "strong", italic: "em" };

// Rendu des blocs : un type de bloc = une fonction.
const blockRenderers = {
  paragraph: (block) => el("p", { class: "block-paragraph" }, renderSpans(block.spans)),
};

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...children);
  return node;
}

function renderSpans(spans) {
  return spans.map((span) =>
    span.marks.reduce((node, mark) => (markTags[mark] ? el(markTags[mark], {}, [node]) : node), document.createTextNode(span.text)),
  );
}

function renderBlock(block) {
  const render = blockRenderers[block.type];
  if (!render) {
    console.warn("type de bloc non pris en charge :", block.type);
    return document.createTextNode("");
  }
  return render(block);
}

function pageHref(workspace, pageId) {
  return `#/${encodeURIComponent(workspace)}/${pageId.split("/").map(encodeURIComponent).join("/")}`;
}

async function api(path) {
  const response = await fetch(`/api${path}`);
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail || response.statusText);
  return body;
}

// --- Pages dépliées dans l'arborescence (mémorisées dans ce navigateur seulement) ---

const expanded = new Set(load("expanded", []));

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

function toggleKey(workspace, pageId) {
  return `${workspace}:${pageId}`;
}

// --- Barre latérale ---

function renderTree(workspace, root, currentId) {
  // Les ancêtres de la page courante sont toujours dépliés.
  const parts = currentId.split("/");
  for (let i = 1; i < parts.length; i++) expanded.add(toggleKey(workspace, parts.slice(0, i).join("/")));
  save("expanded", [...expanded]);

  const renderNode = (node, depth) => {
    const key = toggleKey(workspace, node.id);
    const isOpen = expanded.has(key);
    const hasChildren = node.children.length > 0;
    const row = el("div", { class: `tree-row${node.id === currentId ? " current" : ""}`, style: `padding-left:${depth * 14}px` }, [
      hasChildren
        ? el(
            "button",
            {
              class: "toggle",
              type: "button",
              "aria-expanded": String(isOpen),
              "aria-label": `${isOpen ? "Replier" : "Déplier"} ${node.title}`,
              onclick: () => {
                isOpen ? expanded.delete(key) : expanded.add(key);
                save("expanded", [...expanded]);
                renderTree(workspace, root, currentId);
              },
            },
            ["▶"],
          )
        : el("span", { class: "toggle-spacer" }),
      el("a", { class: "tree-link", href: pageHref(workspace, node.id), title: node.title }, [node.title]),
    ]);
    const items = [row];
    if (hasChildren && isOpen) items.push(el("ul", {}, node.children.map((child) => renderNode(child, depth + 1))));
    return el("li", {}, items);
  };

  tree.replaceChildren(el("ul", {}, [renderNode(root, 0)]));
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
  );
}

function setMenuOpen(open) {
  workspaceMenu.hidden = !open;
  workspaceButton.setAttribute("aria-expanded", String(open));
}

function setSidebarOpen(open) {
  sidebar.classList.toggle("open", open);
  backdrop.hidden = !open;
}

workspaceButton.addEventListener("click", (event) => {
  event.stopPropagation();
  setMenuOpen(workspaceMenu.hidden);
});
document.addEventListener("click", (event) => {
  if (!workspaceMenu.contains(event.target)) setMenuOpen(false);
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    setMenuOpen(false);
    setSidebarOpen(false);
  }
});
$("menu-button").addEventListener("click", () => setSidebarOpen(true));
backdrop.addEventListener("click", () => setSidebarOpen(false));

// --- Contenu ---

function renderBreadcrumb(workspace, items) {
  breadcrumb.replaceChildren(
    ...items.flatMap((item, i) => {
      const last = i === items.length - 1;
      const node = last ? el("span", { class: "current" }, [item.title]) : el("a", { href: pageHref(workspace, item.id) }, [item.title]);
      return i === 0 ? [node] : [el("span", { class: "sep" }, ["/"]), node];
    }),
  );
}

function renderPage(workspace, page) {
  document.title = page.title;
  renderBreadcrumb(workspace, page.breadcrumb);
  const children = page.children.length
    ? [
        el("section", { class: "children" }, [
          el("h2", {}, ["Pages"]),
          el("ul", { class: "page-list" }, page.children.map((p) => el("li", {}, [el("a", { href: pageHref(workspace, p.id) }, [p.title])]))),
        ]),
      ]
    : [];
  content.replaceChildren(el("h1", {}, [page.title]), ...page.blocks.map(renderBlock), ...children);
}

function renderError(message) {
  breadcrumb.replaceChildren();
  content.replaceChildren(el("h1", {}, ["Erreur"]), el("p", { class: "error" }, [message]), el("p", {}, [el("a", { href: "#/" }, ["Retour à l'accueil"])]));
}

// --- Navigation ---

async function route() {
  setMenuOpen(false);
  setSidebarOpen(false);
  const [workspace, ...rest] = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  try {
    const workspaces = await api("/workspaces");
    if (!workspace) {
      if (!workspaces.length) return renderError("Aucun workspace.");
      return location.replace(pageHref(workspaces[0].name, workspaces[0].main_page));
    }
    if (!rest.length) {
      const ws = await api(`/workspaces/${encodeURIComponent(workspace)}`);
      return location.replace(pageHref(ws.name, ws.main_page));
    }
    const pageId = rest.join("/");
    const [root, page] = await Promise.all([
      api(`/workspaces/${encodeURIComponent(workspace)}/tree`),
      api(`/workspaces/${encodeURIComponent(workspace)}/pages/${rest.map(encodeURIComponent).join("/")}`),
    ]);
    renderSwitcher(workspaces, workspace);
    renderTree(workspace, root, pageId);
    renderPage(workspace, page);
  } catch (error) {
    renderError(error.message);
  }
}

window.addEventListener("hashchange", route);
route();

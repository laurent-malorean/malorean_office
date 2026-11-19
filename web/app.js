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
// Le titre de la page occupe <h1> : un titre de niveau n dans le contenu devient <h(n+1)>.
const blockRenderers = {
  paragraph: (block) => el("p", { class: "block-paragraph" }, renderSpans(block.spans)),
  heading: (block) => el(`h${block.level + 1}`, { class: `block-heading level-${block.level}` }, renderSpans(block.spans)),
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
  if (!event.target.closest(".workspace-menu, .crumb-menu, .outline")) closeMenus();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeMenus();
    setSidebarOpen(false);
  }
});
$("menu-button").addEventListener("click", () => setSidebarOpen(true));
backdrop.addEventListener("click", () => setSidebarOpen(false));

// --- Contenu ---

function findNode(node, id) {
  if (node.id === id) return node;
  for (const child of node.children) {
    const found = findNode(child, id);
    if (found) return found;
  }
  return null;
}

// Fil d'Ariane : un clic sur un élément propose d'aller sur cette page ou sur l'une de ses pages enfants.
function renderBreadcrumb(workspace, items, root) {
  breadcrumb.replaceChildren(
    ...items.flatMap((item, i) => {
      const last = i === items.length - 1;
      const children = findNode(root, item.id)?.children ?? [];
      const nextId = items[i + 1]?.id;
      const label = el("span", { class: last ? "crumb current" : "crumb" }, [item.title]);
      let node;
      if (!children.length) {
        node = last ? label : el("a", { class: "crumb", href: pageHref(workspace, item.id) }, [item.title]);
      } else {
        const menu = el("ul", { class: "crumb-menu", role: "menu", hidden: "" }, [
          el("li", { role: "none" }, [el("a", { role: "menuitem", class: "crumb-self", href: pageHref(workspace, item.id) }, [item.title])]),
          el("li", { role: "separator", class: "crumb-sep" }),
          ...children.map((child) =>
            el("li", { role: "none" }, [
              el("a", { role: "menuitem", href: pageHref(workspace, child.id) }, [
                el("span", { class: "crumb-child-title" }, [child.title]),
                ...(child.id === nextId ? [el("span", { class: "check" }, ["✓"])] : []),
              ]),
            ]),
          ),
        ]);
        const button = el(
          "button",
          {
            type: "button",
            class: last ? "crumb current" : "crumb",
            "aria-haspopup": "menu",
            "aria-expanded": "false",
            onclick: (event) => {
              event.stopPropagation();
              const open = menu.hidden;
              closeMenus();
              menu.hidden = !open;
              button.setAttribute("aria-expanded", String(open));
            },
          },
          [item.title],
        );
        node = el("span", { class: "crumb-wrap" }, [button, menu]);
      }
      return i === 0 ? [node] : [el("span", { class: "sep" }, ["/"]), node];
    }),
  );
}

function closeMenus() {
  setMenuOpen(false);
  if (outlineIsOverlay()) setOutlineOpen(false);
  for (const menu of breadcrumb.querySelectorAll(".crumb-menu")) menu.hidden = true;
  for (const button of breadcrumb.querySelectorAll("button.crumb")) button.setAttribute("aria-expanded", "false");
}

function renderPage(workspace, page, root) {
  document.title = page.title;
  renderBreadcrumb(workspace, page.breadcrumb, root);
  const children = page.children.length
    ? [
        el("section", { class: "children" }, [
          el("h2", {}, ["Pages"]),
          el("ul", { class: "page-list" }, page.children.map((p) => el("li", {}, [el("a", { href: pageHref(workspace, p.id) }, [p.title])]))),
        ]),
      ]
    : [];
  content.replaceChildren(el("h1", {}, [page.title]), ...page.blocks.map(renderBlock), ...children);
  renderOutline();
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

function renderError(message) {
  breadcrumb.replaceChildren();
  content.replaceChildren(el("h1", {}, ["Erreur"]), el("p", { class: "error" }, [message]), el("p", {}, [el("a", { href: "#/" }, ["Retour à l'accueil"])]));
}

// --- Navigation ---

async function route() {
  closeMenus();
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
    renderPage(workspace, page, root);
  } catch (error) {
    renderError(error.message);
  }
}

window.addEventListener("hashchange", route);
route();

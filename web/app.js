// Front de lecture : client de l'API, sans étape de build.
// Routes : #/  →  liste des workspaces ; #/<workspace>  →  page principale ; #/<workspace>/<page>  →  page.

const content = document.getElementById("content");
const breadcrumb = document.getElementById("breadcrumb");

// Rendu des mises en forme en ligne : une marque = une balise.
const markTags = { bold: "strong", italic: "em" };

// Rendu des blocs : un type de bloc = une fonction.
const blockRenderers = {
  paragraph: (block) => el("p", { class: "block-paragraph" }, renderSpans(block.spans)),
};

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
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

function pageList(workspace, pages) {
  return el("ul", { class: "page-list" }, pages.map((p) => el("li", {}, [el("a", { href: pageHref(workspace, p.id) }, [p.title])])));
}

async function api(path) {
  const response = await fetch(`/api${path}`);
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail || response.statusText);
  return body;
}

async function showWorkspaces() {
  const workspaces = await api("/workspaces");
  document.title = "Wiki";
  breadcrumb.replaceChildren();
  content.replaceChildren(
    el("h1", {}, ["Workspaces"]),
    workspaces.length
      ? el("ul", { class: "page-list" }, workspaces.map((w) => el("li", {}, [el("a", { href: pageHref(w.name, w.main_page) }, [w.name])])))
      : el("p", { class: "empty" }, ["Aucun workspace."]),
  );
}

async function showPage(workspace, pageId) {
  const page = await api(`/workspaces/${encodeURIComponent(workspace)}/pages/${pageId}`);
  document.title = page.title;
  breadcrumb.replaceChildren(
    ...page.breadcrumb.flatMap((item, i) => {
      const last = i === page.breadcrumb.length - 1;
      const node = last ? el("span", { class: "current" }, [item.title]) : el("a", { href: pageHref(workspace, item.id) }, [item.title]);
      return i === 0 ? [node] : [el("span", { class: "sep" }, ["/"]), node];
    }),
  );
  const children = page.children.length
    ? [el("section", { class: "children" }, [el("h2", {}, ["Pages"]), pageList(workspace, page.children)])]
    : [];
  content.replaceChildren(el("h1", {}, [page.title]), ...page.blocks.map(renderBlock), ...children);
}

async function route() {
  const [workspace, ...rest] = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  try {
    if (!workspace) return await showWorkspaces();
    if (!rest.length) {
      const ws = await api(`/workspaces/${encodeURIComponent(workspace)}`);
      return location.replace(pageHref(ws.name, ws.main_page));
    }
    await showPage(workspace, rest.map(encodeURIComponent).join("/"));
  } catch (error) {
    breadcrumb.replaceChildren();
    content.replaceChildren(el("h1", {}, ["Erreur"]), el("p", { class: "error" }, [error.message]), el("p", {}, [el("a", { href: "#/" }, ["Retour aux workspaces"])]));
  }
}

window.addEventListener("hashchange", route);
route();

// L'arborescence de la barre latérale.
// Seulement les pages qui ont des sous-pages, une branche à la fois : déplier une page ne demande que sa branche, et
// ouvrir une page déplie le chemin qui y mène (ses branches sont relues à chaque page). Rien n'est gardé d'une
// visite à l'autre : les branches reçues et celles dépliées ou repliées à la main ne durent que le temps de la visite.

import { pageUrl } from "./api-client.js";
import { $, el, pageHref } from "./dom.js";
import { watchWorkspace } from "./live.js";
import { notify } from "./notify.js";

export function createSidebarTree({ api }) {
  const tree = $("tree");

  const branches = new Map(); // « workspace:page » → la branche reçue
  const asked = new Set(); // « workspace:page » des branches demandées, pas encore reçues
  const toggled = new Map(); // « workspace:page » → dépliée (true) ou repliée (false) à la main pendant la visite
  let shownTree = null; // { workspace, mainId, currentId } : l'arborescence affichée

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

  return { renderTree, openPathTo, watch };
}

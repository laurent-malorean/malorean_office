// Éditeur de carte mentale : des racines placées librement, chacune portant un arbre de nœuds rangés d'eux-mêmes
// à droite de leur parent ; dans l'arbre d'une racine, les nœuds d'un même niveau ont la même largeur et forment
// une colonne. La carte entière est enregistrée après chaque changement (version vérifiée).
//
// Souris et clavier :
//   double-clic sur le vide : nouvelle racine ; double-clic sur un nœud (ou F2) : modifier son texte
//   nœud choisi : Tab = un enfant, Entrée = un frère, Suppr = le supprimer avec sa branche
//   pendant la saisie : Maj+Entrée = une ligne de plus ; les lignes sous le titre sont la note du nœud (Markdown)
//   Ctrl+Z (Cmd+Z) : annuler les derniers changements, un à un
//   bouton au bord d'un nœud qui a des enfants : replier ou déplier sa branche (retenu dans le navigateur)
//   bouton « Exporter en image » : la carte entière en PNG (telle qu'affichée, branches repliées comprises)
//   clic droit (ou appui long sur écran tactile) sur un nœud : sa couleur (celles des canevas Obsidian ; elle ne
//   vaut que pour lui), et les actions
//   glisser un nœud au milieu d'un autre : il en devient l'enfant ; sur son bord haut ou bas : il se place
//   au-dessus ou en dessous (parmi ses frères) ; sur le vide : il devient une racine
//   glisser le fond : déplacer la vue ; Ctrl + molette (ou pincer) : zoomer ; molette : déplacer la vue

import { notify } from "./notify.js";
import { confirmDialog } from "./confirm.js";
import * as mapTree from "./mindmap-tree.js";
import { countNodes, inTree, isInside, round } from "./mindmap-tree.js";
import { fitView, zoomAt } from "./mindmap-layout.js";
import { createMenu, createSurface, drawMap, markSelected } from "./mindmap-view.js";
import { exportImage } from "./mindmap-export.js";
import { syncedDocument } from "./synced-document.js";

// L'écran, en parties : le modèle de l'arbre (mindmap-tree.js) et la mise en page (mindmap-layout.js), sans écran et
// testés sans navigateur ; l'affichage (mindmap-view.js) ; l'export en image (mindmap-export.js) ; et ce module, qui
// tient l'état, traduit chaque geste en opération sur le modèle et enregistre la carte (synced-document.js).

const UNDO_LIMIT = 50;
const ZOOM_STEP = 1.2;
const DRAG_THRESHOLD = 4;
const LONG_PRESS = 500; // ms : un appui tactile maintenu ouvre le menu du nœud

export async function attachMindMap({ container, workspace, pageId, api }) {
  const url = `/workspaces/${encodeURIComponent(workspace)}/mindmap/${pageId.split("/").map(encodeURIComponent).join("/")}`;
  const loaded = await api(url);
  let roots = loaded.roots;
  let selected = null; // chemin du nœud choisi : [racine, enfant, petit-enfant…]
  let editing = null; // { path, isNew }
  let view = { x: 0, y: 0, scale: 1 };
  let boxes = new Map(); // la place de chaque nœud affiché, après le dernier dessin

  // Branches repliées : une préférence d'affichage, gardée dans le navigateur (la carte, elle, ne change pas).
  const foldsKey = `wiki.carte.replis:${workspace}/${pageId}`;
  const restoreFolds = () => {
    let paths = [];
    try {
      paths = JSON.parse(localStorage.getItem(foldsKey) ?? "[]");
    } catch {
      /* sans stockage : tout est déplié */
    }
    mapTree.restoreFolds(roots, paths);
  };
  const saveFolds = () => {
    try {
      localStorage.setItem(foldsKey, JSON.stringify(mapTree.foldedPaths(roots)));
    } catch {
      /* préférence de confort : sans stockage, elle vaut le temps de la visite */
    }
  };

  const nodeAt = (path) => mapTree.nodeAt(roots, path);

  // --- Enregistrement : la carte entière, un enregistrement à la fois (synced-document.js) ---
  // replay(arbre) : refait le changement sur une autre version de la carte. Si la carte a changé ailleurs
  // entre-temps (une IA, un autre onglet), le changement y est refait, puis enregistré : les deux sont gardés.
  // Sans replay (ou s'il ne s'applique plus), la carte est rechargée.

  const plain = (tree) =>
    JSON.parse(JSON.stringify(tree, (key, value) => (key.endsWith("_blocks") || key === "folded" ? undefined : value)));
  // Annuler : la carte telle qu'elle était avant chacun de nos derniers changements.
  const undoStack = [];
  const doc = syncedDocument({
    api, url, field: "roots", version: loaded.version,
    content: () => roots,
    plain,
    adopt,
    notify,
    labels: { kept: "La carte sera enregistrée au prochain changement.", reloaded: "La carte est rechargée." },
    editing: () => editing !== null,
    onReload: () => (editing = null),
  });
  function save({ reload = false, replay = null, undoing = false } = {}) {
    if (!undoing) undoStack.push(doc.latest);
    if (undoStack.length > UNDO_LIMIT) undoStack.shift();
    const resolve = replay && ((fresh) => (replay(fresh.roots) !== false ? plain(fresh.roots) : null));
    doc.save({ reload, resolve });
  }

  // Une version de la carte venue du serveur : elle remplace la nôtre (le nœud choisi reste choisi s'il existe).
  // Changée par quelqu'un d'autre (external) : on n'annule plus nos changements d'avant, qui défairaient les siens.
  function adopt(fresh, { external }) {
    roots = fresh.roots;
    restoreFolds();
    if (external) undoStack.length = 0;
    if (selected && !inTree(roots, selected)) selected = null;
    render();
  }

  // --- Affichage ---

  const act = {
    zoomIn: () => zoomBy(ZOOM_STEP),
    zoomOut: () => zoomBy(1 / ZOOM_STEP),
    fitAll: () => fitAll(),
    exportPng: () => exportImage({ nodes: dom.nodes, links: dom.links, boxes, surface: dom.surface, title: loaded.title }),
    toggleFold: (node) => ((node.folded = !node.folded), render()),
    finishEditing,
    addChildOfSelected: () => addChild(selected),
    setColor,
    addChild: (path) => addChild(path),
    addSibling: (path) => addSibling(path),
    startEditing: (path) => startEditing(path),
    remove: (path) => remove(path),
  };
  const dom = createSurface(act);
  const { surface, world, nodes } = dom;
  const menu = createMenu(surface, act);
  container.replaceChildren(surface);

  function render() {
    boxes = drawMap(dom, { roots, selected, editing, workspace }, act);
    saveFolds();
    surface.querySelector(".mindmap-input")?.focus();
  }

  function select(path) {
    selected = path;
    markSelected(nodes, path);
  }

  function applyView() {
    world.style.transform = `translate(${round(view.x)}px, ${round(view.y)}px) scale(${round(view.scale, 3)})`;
  }

  // --- Saisie du texte d'un nœud ---

  function startEditing(path, isNew = false) {
    selected = path;
    editing = { path, isNew };
    render();
  }

  // Fin de la saisie (keep : valider ; value : le texte saisi ; then : la suite, par exemple ajouter un enfant).
  function finishEditing(keep, value, then) {
    const { path, isNew } = editing;
    editing = null;
    const node = nodeAt(path);
    const { text, note } = mapTree.parseInput(value);
    if (!keep || !text) {
      // Annulée, ou vidée : un nœud tout juste créé disparaît ; un nœud vidé est supprimé.
      if (isNew || (keep && !text)) {
        const before = node.text;
        mapTree.deleteNode(roots, path);
        selected = path.length > 1 ? path.slice(0, -1) : null;
        if (!isNew) save({ replay: (tree) => mapTree.removeIn(tree, path, before) });
      }
      render();
      surface.focus();
      doc.resume();
      return;
    }
    const before = node.text;
    const changed = mapTree.writeText(node, text, note);
    selected = path;
    const replay = isNew
      ? (tree) => mapTree.replayAdded(tree, path, node)
      : (tree) => mapTree.replayEdited(tree, path, before, text, note);
    // Titre ou note modifiés : relus après l'enregistrement, le serveur les donne mis en forme.
    if (changed || isNew) save({ reload: true, replay });
    else doc.resume();
    render();
    surface.focus();
    then?.();
  }

  // --- Ajouter, supprimer, colorer ---

  const addRoot = (x, y) => startEditing(mapTree.newRoot(roots, x, y), true);

  function addChild(path) {
    if (path) startEditing(mapTree.newChild(roots, path), true);
  }

  function addSibling(path) {
    if (!path) return;
    // Une racine : la suivante se place sous elle et sa branche.
    const below = Math.max(...[...boxes.values()].filter((b) => b.path[0] === path[0]).map((b) => b.y + b.h));
    startEditing(mapTree.newSibling(roots, path, below), true);
  }

  async function remove(path) {
    const node = nodeAt(path);
    const count = countNodes(node) - 1;
    if (count > 0) {
      const ok = await confirmDialog({
        title: "Supprimer ce nœud ?",
        message: `« ${node.text} » sera supprimé, avec ${count} nœud${count > 1 ? "s" : ""} en dessous.`,
        confirm: "Supprimer",
      });
      if (!ok) return surface.focus();
    }
    mapTree.deleteNode(roots, path);
    selected = null;
    save({ replay: (tree) => mapTree.removeIn(tree, path, node.text) });
    render();
    surface.focus();
  }

  function setColor(path, color) {
    const text = nodeAt(path).text;
    if (!mapTree.setColor(roots, path, color)) return;
    save({ replay: (tree) => mapTree.repaint(tree, path, text, color) });
    render();
  }

  // --- Menu du clic droit ---

  function openMenu(path, clientX, clientY) {
    menu.open(path, nodeAt(path).color ?? "", clientX, clientY);
  }

  surface.addEventListener("contextmenu", (event) => {
    const element = document.elementFromPoint(event.clientX, event.clientY)?.closest(".mindmap-node");
    if (!element) return;
    event.preventDefault();
    const path = element.dataset.path.split(".").map(Number);
    select(path);
    openMenu(path, event.clientX, event.clientY);
  });

  // --- Déplacer un nœud (glisser-déposer) ou la vue ---

  const toWorld = (clientX, clientY) => {
    const rect = surface.getBoundingClientRect();
    return [(clientX - rect.left - view.x) / view.scale, (clientY - rect.top - view.y) / view.scale];
  };

  // drop : { path, place } — place « child » (devenir son enfant), « before » ou « after » (se placer au-dessus
  // ou en dessous de lui) ; null : sur le vide.
  function moveNode(path, drop, dropX, dropY) {
    if (!mapTree.moveNode(roots, path, drop, dropX, dropY)) return false; // rien ne change
    selected = null;
    save();
    render();
    return true;
  }

  let gesture = null;
  const pointers = new Map(); // pour le pincement (deux doigts)

  surface.addEventListener("pointerdown", (event) => {
    if (event.target.closest(".mindmap-menu")) return;
    menu.close();
    if (event.target.closest("a, .mindmap-fold")) return; // un lien s'ouvre, le bouton replie : le nœud ne bouge pas
    if (event.button !== 0 || event.target.closest(".mindmap-toolbar, .mindmap-input")) return;
    surface.focus();
    pointers.set(event.pointerId, [event.clientX, event.clientY]);
    const element = event.target.closest(".mindmap-node");
    if (pointers.size === 2) {
      gesture = { pinch: distance(), scale: view.scale };
      return;
    }
    gesture = element
      ? { node: element, path: element.dataset.path.split(".").map(Number), startX: event.clientX, startY: event.clientY, moved: false }
      : { pan: true, startX: event.clientX, startY: event.clientY, viewX: view.x, viewY: view.y };
    if (element && event.pointerType !== "mouse") {
      // Écran tactile : pas de clic droit ; un appui maintenu sans bouger ouvre le menu du nœud.
      const pressed = gesture;
      pressed.longPress = setTimeout(() => {
        if (gesture !== pressed || pressed.moved) return;
        gesture = null;
        select(pressed.path);
        openMenu(pressed.path, pressed.startX, pressed.startY);
      }, LONG_PRESS);
    }
    try {
      surface.setPointerCapture(event.pointerId);
    } catch {
      /* pointeur déjà relâché : rien à suivre */
    }
  });

  surface.addEventListener("pointermove", (event) => {
    if (!gesture) return;
    pointers.set(event.pointerId, [event.clientX, event.clientY]);
    if (gesture.pinch) {
      const rect = surface.getBoundingClientRect();
      zoomTo(gesture.scale * (distance() / gesture.pinch), rect.width / 2, rect.height / 2);
      return;
    }
    const dx = event.clientX - gesture.startX;
    const dy = event.clientY - gesture.startY;
    if (gesture.pan) {
      view.x = gesture.viewX + dx;
      view.y = gesture.viewY + dy;
      applyView();
      return;
    }
    if (!gesture.moved && Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
    gesture.moved = true;
    clearTimeout(gesture.longPress);
    gesture.node.classList.add("dragging");
    gesture.node.style.transform = `translate(${dx / view.scale}px, ${dy / view.scale}px)`;
    gesture.target = dropTarget(event.clientX, event.clientY, gesture.path);
  });

  const finishGesture = (event) => {
    pointers.delete(event.pointerId);
    const done = gesture;
    gesture = null;
    clearTimeout(done?.longPress);
    if (!done || done.pan || done.pinch) return;
    if (!done.moved) return select(done.path);
    const box = boxes.get(done.path.join("."));
    const dx = (event.clientX - done.startX) / view.scale;
    const dy = (event.clientY - done.startY) / view.scale;
    if (!moveNode(done.path, done.target, box.x + dx, box.y + dy)) render();
  };
  surface.addEventListener("pointerup", finishGesture);
  surface.addEventListener("pointercancel", finishGesture);

  // Où déposer : au milieu d'un nœud, il devient le parent ; sur son quart haut ou bas, le nœud déplacé se place
  // au-dessus ou en dessous de lui (une racine, placée librement, n'a que le milieu).
  function dropTarget(clientX, clientY, dragged) {
    for (const element of nodes.querySelectorAll(".drop-target, .drop-before, .drop-after")) {
      element.classList.remove("drop-target", "drop-before", "drop-after");
    }
    const under = document.elementsFromPoint(clientX, clientY).find((e) => e.classList?.contains("mindmap-node") && !e.classList.contains("dragging"));
    if (!under) return null;
    const path = under.dataset.path.split(".").map(Number);
    if (isInside(path, dragged)) return null; // sa propre branche
    const rect = under.getBoundingClientRect();
    const share = (clientY - rect.top) / rect.height;
    const place = path.length === 1 ? "child" : share < 0.25 ? "before" : share > 0.75 ? "after" : "child";
    under.classList.add({ child: "drop-target", before: "drop-before", after: "drop-after" }[place]);
    return { path, place };
  }

  const distance = () => {
    const [[x1, y1], [x2, y2]] = [...pointers.values()];
    return Math.hypot(x2 - x1, y2 - y1) || 1;
  };

  surface.addEventListener("dblclick", (event) => {
    // Le pointeur est capturé par la surface pendant un clic : le nœud est celui qui est sous le pointeur.
    const element = document.elementFromPoint(event.clientX, event.clientY)?.closest(".mindmap-node");
    if (element) return startEditing(element.dataset.path.split(".").map(Number));
    if (event.target.closest(".mindmap-toolbar, .mindmap-menu")) return;
    const [x, y] = toWorld(event.clientX, event.clientY);
    addRoot(x - 12, y - 16); // le champ de saisie apparaît sous le pointeur
  });

  surface.addEventListener(
    "wheel",
    (event) => {
      event.preventDefault();
      if (event.ctrlKey || event.metaKey) {
        const rect = surface.getBoundingClientRect();
        zoomTo(view.scale * Math.exp(-event.deltaY / 200), event.clientX - rect.left, event.clientY - rect.top);
      } else {
        view.x -= event.deltaX;
        view.y -= event.deltaY;
        applyView();
      }
    },
    { passive: false },
  );

  // --- Clavier ---

  function undo() {
    const previous = undoStack.pop();
    if (!previous) return;
    roots = previous;
    selected = null;
    save({ reload: true, undoing: true }); // relue ensuite : titres et notes mis en forme
    render();
  }

  surface.addEventListener("keydown", (event) => {
    if (editing) return;
    if ((event.ctrlKey || event.metaKey) && !event.shiftKey && event.key.toLowerCase() === "z") {
      event.preventDefault();
      return undo();
    }
    if (!selected) return;
    if (event.key === "Tab") (event.preventDefault(), addChild(selected));
    else if (event.key === "Enter") (event.preventDefault(), addSibling(selected));
    else if (event.key === "Delete" || event.key === "Backspace") (event.preventDefault(), remove(selected));
    else if (event.key === "F2") (event.preventDefault(), startEditing(selected));
    else if (event.key === "Escape") select(null);
  });

  // --- Zoom (calculs : mindmap-layout.js) ---

  function zoomTo(scale, centerX, centerY) {
    view = zoomAt(view, scale, centerX, centerY);
    applyView();
  }

  function zoomBy(factor) {
    const rect = surface.getBoundingClientRect();
    zoomTo(view.scale * factor, rect.width / 2, rect.height / 2);
  }

  function fitAll() {
    const rect = surface.getBoundingClientRect();
    const fitted = fitView(boxes, rect.width, rect.height);
    if (!fitted) return;
    view = fitted;
    applyView();
  }

  restoreFolds();
  render();
  applyView();
  if (roots.length) fitAll();
  return { refresh: () => doc.refresh() };
}

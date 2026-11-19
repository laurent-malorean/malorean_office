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

import { el } from "./dom.js";
import { notify } from "./notify.js";
import { confirmDialog } from "./confirm.js";
import { renderBlocks } from "./render.js";
import { saveQueue } from "./save-queue.js";

// Écart entre deux colonnes : 30 % de la plus grande hauteur que parcourt un lien entre elles, de 48 à 200 px
// (un lien qui descend loin a de la place pour le faire, au lieu d'être presque vertical).
const H_GAP = 48;
const H_GAP_MAX = 200;
const H_GAP_RATIO = 0.3;
// Un nœud au moins 2,5 fois plus large que haut : un nœud trop haut est élargi (sa note passe sur moins de lignes),
// tant que ça le rend moins haut et sans dépasser 800 px.
const MIN_RATIO = 2.5;
const MAX_WIDTH = 800;
const V_GAP = 12; // entre deux frères
const V_GAP_NOTE = 20; // entre deux frères dont l'un a une note
const ROOT_GAP = 40; // sous une racine, pour la racine suivante créée avec Entrée
const UNDO_LIMIT = 50;
const EXPORT_PADDING = 40;
const EXPORT_SCALE = 2; // image deux fois plus fine que l'écran
const ZOOM_STEP = 1.2;
const ZOOM_MIN = 0.2;
const ZOOM_MAX = 3;
const DRAG_THRESHOLD = 4;
const LONG_PRESS = 500; // ms : un appui tactile maintenu ouvre le menu du nœud
const COLORS = [
  ["rouge", "Rouge"],
  ["orange", "Orange"],
  ["jaune", "Jaune"],
  ["vert", "Vert"],
  ["cyan", "Cyan"],
  ["violet", "Violet"],
];

export async function attachMindMap({ container, workspace, pageId, api }) {
  const url = `/workspaces/${encodeURIComponent(workspace)}/mindmap/${pageId.split("/").map(encodeURIComponent).join("/")}`;
  const loaded = await api(url);
  let roots = loaded.roots;
  let version = loaded.version;
  // Branches repliées : une préférence d'affichage, gardée dans le navigateur (la carte, elle, ne change pas).
  const foldsKey = `wiki.carte.replis:${workspace}/${pageId}`;
  const restoreFolds = () => {
    let paths = [];
    try {
      paths = JSON.parse(localStorage.getItem(foldsKey) ?? "[]");
    } catch {
      /* sans stockage : tout est déplié */
    }
    for (const key of paths) {
      const node = inTree(roots, key.split(".").map(Number));
      if (node?.children.length) node.folded = true;
    }
  };
  let selected = null; // chemin du nœud choisi : [racine, enfant, petit-enfant…]
  let editing = null; // { path, isNew }
  const view = { x: 0, y: 0, scale: 1 };

  const links = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  links.classList.add("mindmap-links");
  const nodes = el("div", { class: "mindmap-nodes" });
  const world = el("div", { class: "mindmap-world" }, [links, nodes]);
  const empty = el("p", { class: "mindmap-empty" }, ["Double-cliquez pour ajouter une idée."]);
  const toolbar = el("div", { class: "mindmap-toolbar" }, [
    el("button", { type: "button", class: "button", "aria-label": "Zoom arrière", title: "Zoom arrière", onclick: () => zoomBy(1 / ZOOM_STEP) }, ["−"]),
    el("button", { type: "button", class: "button", "aria-label": "Zoom avant", title: "Zoom avant", onclick: () => zoomBy(ZOOM_STEP) }, ["+"]),
    el("button", { type: "button", class: "button", "aria-label": "Tout afficher", title: "Tout afficher", onclick: () => fitAll() }, ["⤢"]),
    el("button", { type: "button", class: "button", "aria-label": "Exporter en image", title: "Exporter en image (PNG)", onclick: () => exportPng() }, ["⬇"]),
  ]);
  const surface = el("div", { class: "mindmap", role: "application", "aria-label": "Carte mentale", tabindex: "0" }, [world, empty, toolbar]);
  container.replaceChildren(surface);

  // --- Arbre : accès par chemin ---

  const nodeAt = (path) => path.slice(1).reduce((node, i) => node.children[i], roots[path[0]]);
  const siblingsOf = (path) => (path.length === 1 ? roots : nodeAt(path.slice(0, -1)).children);
  const inTree = (tree, path) => path.slice(1).reduce((node, i) => node?.children[i], tree[path[0]]);
  const isInside = (path, ancestor) => ancestor.length <= path.length && ancestor.every((v, i) => path[i] === v);
  const samePath = (a, b) => a && b && a.length === b.length && a.every((v, i) => v === b[i]);

  // --- Enregistrement : un à la fois, dans l'ordre ---
  // replay(arbre) : refait le changement sur une autre version de la carte. Si la carte a changé ailleurs
  // entre-temps (une IA, un autre onglet), elle est relue, le changement y est refait, puis enregistré :
  // les deux changements sont gardés. Sans replay (ou s'il ne s'applique plus), la carte est rechargée.

  const plain = (tree) =>
    JSON.parse(JSON.stringify(tree, (key, value) => (key.endsWith("_blocks") || key === "folded" ? undefined : value)));
  // Annuler : la carte telle qu'elle était avant chacun de nos derniers changements.
  const undoStack = [];
  let lastSaved = plain(roots);
  // Une coupure : on le dit ; les changements restent à l'écran et partent avec le prochain enregistrement.
  const queue = saveQueue((error) => notify(`${error.message} La carte sera enregistrée au prochain changement.`, "error"));
  function save({ reload = false, replay = null, undoing = false } = {}) {
    const snapshot = plain(roots);
    if (!undoing) undoStack.push(lastSaved);
    if (undoStack.length > UNDO_LIMIT) undoStack.shift();
    lastSaved = snapshot;
    queue(async () => {
      try {
        version = (await api(url, { method: "PUT", body: { version, roots: snapshot } })).version;
        if (reload && !editing) await adopt(await api(url), { external: false });
      } catch (error) {
        const fresh = await api(url);
        if (error.status === 409 && replay && replay(fresh.roots) !== false) {
          version = (await api(url, { method: "PUT", body: { version: fresh.version, roots: plain(fresh.roots) } })).version;
          if (!editing) await adopt(await api(url));
          return;
        }
        notify(`${error.message} La carte est rechargée.`, "error");
        editing = null;
        await adopt(fresh);
      }
    });
  }

  // Une version de la carte venue du serveur : elle remplace la nôtre (le nœud choisi reste choisi s'il existe).
  // Changée par quelqu'un d'autre (external) : on n'annule plus nos changements d'avant, qui défairaient les siens.
  async function adopt(fresh, { external = true } = {}) {
    roots = fresh.roots;
    version = fresh.version;
    restoreFolds();
    lastSaved = plain(roots);
    if (external) undoStack.length = 0;
    if (selected && !inTree(roots, selected)) selected = null;
    render();
  }

  // Changée ailleurs : relue et redessinée, sauf pendant une saisie (relue à sa fin).
  let changedMeanwhile = false;
  function refresh() {
    if (editing) {
      changedMeanwhile = true;
      return;
    }
    queue(async () => {
      const fresh = await api(url);
      if (fresh.version !== version && !editing) await adopt(fresh);
    });
  }

  // --- Dessin : les nœuds sont posés, mesurés, élargis à la largeur de leur niveau, puis rangés en colonnes ---

  const boxes = new Map(); // "0.1.2" → { x, y, w, h, path }

  function render() {
    nodes.replaceChildren();
    boxes.clear();
    const elements = new Map();
    const draw = (node, path) => {
      const key = path.join(".");
      const classes = [
        "mindmap-node",
        path.length === 1 ? "root" : "",
        samePath(path, selected) ? "selected" : "",
        node.color ? `color-${node.color}` : "",
      ];
      // Niveau 1 (racine), 2, 3, puis 4 pour tous les niveaux plus profonds : il donne la taille du nœud.
      const element = el("div", { class: classes.filter(Boolean).join(" "), "data-path": key, "data-level": Math.min(path.length, 4) });
      if (node.children.length) element.append(foldButton(node));
      if (editing && samePath(path, editing.path)) element.append(textInput(node));
      else {
        // Le titre mis en forme (gras, liens…) par le serveur ; à défaut (tout juste saisi), son texte.
        const title = node.title_blocks?.length ? renderBlocks(node.title_blocks, { workspace }) : [node.text];
        element.append(el("div", { class: "mindmap-title" }, title));
        if (node.note_blocks?.length) element.append(el("div", { class: "mindmap-note" }, renderBlocks(node.note_blocks, { workspace })));
      }
      nodes.append(element);
      elements.set(key, element);
      shown(node).forEach((child, i) => draw(child, [...path, i]));
    };
    roots.forEach((root, i) => draw(root, [i]));

    // Largeur de chaque niveau, dans l'arbre de chaque racine : celle dont a besoin son nœud le plus exigeant.
    const levels = roots.map(() => []);
    for (const [key, element] of elements) {
      const path = key.split(".");
      const level = path.length - 1;
      levels[path[0]][level] = Math.max(levels[path[0]][level] ?? 0, wantedWidth(element));
    }
    for (const [key, element] of elements) {
      const path = key.split(".");
      element.style.width = `${levels[path[0]][path.length - 1]}px`;
      const note = element.querySelector(".mindmap-note");
      if (note) note.style.maxWidth = "none"; // la note occupe toute la largeur du nœud
    }
    const size = (key) => ({ w: elements.get(key).offsetWidth, h: elements.get(key).offsetHeight });
    const gapAfter = (children, i) => (children[i].note || children[i + 1].note ? V_GAP_NOTE : V_GAP);
    const stacked = (children, heights) =>
      heights.reduce((a, b) => a + b, 0) + heights.slice(1).reduce((sum, _, i) => sum + gapAfter(children, i), 0);
    const height = (node, path) => {
      const own = size(path.join(".")).h;
      return Math.max(own, stacked(shown(node), shown(node).map((child, i) => height(child, [...path, i]))));
    };

    // 1. Hauteurs : chaque branche est centrée sur son parent.
    const centers = new Map();
    const placeY = (node, path, centerY) => {
      centers.set(path.join("."), centerY);
      const children = shown(node);
      const heights = children.map((child, i) => height(child, [...path, i]));
      let top = centerY - stacked(children, heights) / 2;
      children.forEach((child, i) => {
        placeY(child, [...path, i], top + heights[i] / 2);
        top += heights[i] + (i < children.length - 1 ? gapAfter(children, i) : 0);
      });
    };
    roots.forEach((root, i) => placeY(root, [i], root.y + size(String(i)).h / 2));

    // 2. Colonnes : l'écart après chaque niveau, d'après le lien le plus haut qui le traverse (même écart pour
    // tout le niveau, pour que les colonnes restent alignées).
    const gaps = roots.map(() => []);
    for (const [key, centerY] of centers) {
      const path = key.split(".");
      if (path.length < 2) continue;
      const parentLevel = path.length - 2;
      const rise = Math.abs(centerY - centers.get(path.slice(0, -1).join(".")));
      gaps[path[0]][parentLevel] = Math.max(gaps[path[0]][parentLevel] ?? 0, rise);
    }
    const gap = (root, level) => Math.min(H_GAP_MAX, Math.max(H_GAP, H_GAP_RATIO * (gaps[root][level] ?? 0)));
    for (const [key, centerY] of centers) {
      const path = key.split(".").map(Number);
      const { w, h } = size(key);
      let x = roots[path[0]].x;
      for (let level = 0; level < path.length - 1; level++) x += levels[path[0]][level] + gap(path[0], level);
      boxes.set(key, { x, y: centerY - h / 2, w, h, path });
    }

    for (const [key, box] of boxes) {
      Object.assign(elements.get(key).style, { left: `${box.x}px`, top: `${box.y}px` });
    }
    links.replaceChildren(
      ...[...boxes.values()]
        .filter((box) => box.path.length > 1)
        .map((box) => {
          const parent = boxes.get(box.path.slice(0, -1).join("."));
          const [x1, y1] = [parent.x + parent.w, parent.y + parent.h / 2];
          const [x2, y2] = [box.x, box.y + box.h / 2];
          // Courbe qui part et arrive à l'horizontale, sur la moitié de l'écart de chaque côté.
          const bend = (x2 - x1) / 2;
          const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
          path.setAttribute("d", `M ${x1} ${y1} C ${x1 + bend} ${y1}, ${x2 - bend} ${y2}, ${x2} ${y2}`);
          return path;
        }),
    );
    empty.hidden = roots.length > 0;
    saveFolds();
    surface.querySelector(".mindmap-input")?.focus();
  }

  // --- Replier, déplier une branche ---

  const shown = (node) => (node.folded ? [] : node.children);

  function foldButton(node) {
    const hidden = countNodes(node) - 1;
    const button = el(
      "button",
      { type: "button", class: "mindmap-fold", "aria-label": node.folded ? "Déplier la branche" : "Replier la branche" },
      [node.folded ? `+${hidden}` : "−"],
    );
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      node.folded = !node.folded;
      render();
    });
    button.addEventListener("dblclick", (event) => event.stopPropagation());
    return button;
  }

  // Les chemins des branches repliées, gardés après chaque dessin (un nœud déplacé garde son état).
  function saveFolds() {
    const paths = [];
    const visit = (node, path) => {
      if (node.folded) paths.push(path.join("."));
      node.children.forEach((child, i) => visit(child, [...path, i]));
    };
    roots.forEach((root, i) => visit(root, [i]));
    try {
      localStorage.setItem(foldsKey, JSON.stringify(paths));
    } catch {
      /* préférence de confort : sans stockage, elle vaut le temps de la visite */
    }
  }

  // La largeur dont un nœud a besoin : la sienne, élargie tant qu'il est moins de MIN_RATIO fois plus large que haut,
  // que ça le rend moins haut (une note de puces courtes ne gagne rien à s'élargir) et sans dépasser MAX_WIDTH.
  function wantedWidth(element) {
    let width = element.offsetWidth;
    let height = element.offsetHeight;
    if (width >= MIN_RATIO * height) return width;
    const note = element.querySelector(".mindmap-note");
    if (note) note.style.maxWidth = "none";
    while (width < MIN_RATIO * height && width < MAX_WIDTH) {
      const next = Math.min(MAX_WIDTH, Math.max(width * 1.15, Math.sqrt(MIN_RATIO * width * height)));
      element.style.width = `${next}px`;
      const nextHeight = element.offsetHeight;
      if (nextHeight >= height) break; // plus large ne le rend plus moins haut : on garde la largeur d'avant
      width = next;
      height = nextHeight;
    }
    return width;
  }

  // Choisir un nœud ne redessine pas la carte : un double-clic doit retrouver le même élément.
  function select(path) {
    selected = path;
    for (const element of nodes.querySelectorAll(".mindmap-node")) {
      element.classList.toggle("selected", samePath(element.dataset.path.split(".").map(Number), path));
    }
  }

  function applyView() {
    world.style.transform = `translate(${round(view.x)}px, ${round(view.y)}px) scale(${round(view.scale, 3)})`;
  }

  // --- Saisie du texte d'un nœud ---

  // La saisie : le titre sur la première ligne, la note (facultative) sur les suivantes.
  function textInput(node) {
    const input = el("textarea", { class: "mindmap-input", "aria-label": "Texte du nœud", rows: 1 });
    input.value = node.note ? `${node.text}\n${node.note}` : node.text;
    const fit = () => {
      const lines = input.value.split("\n");
      input.rows = lines.length;
      input.cols = Math.max(12, ...lines.map((line) => line.length + 2));
    };
    fit();
    let done = false;
    const finish = (keep, then) => {
      if (done) return;
      done = true;
      const { path, isNew } = editing;
      editing = null;
      const [title, ...rest] = input.value.split("\n");
      const text = title.trim();
      const note = rest.map((line) => line.trimEnd()).join("\n").replace(/^\n+|\n+$/g, "");
      const meanwhile = changedMeanwhile;
      changedMeanwhile = false;
      if (!keep || !text) {
        if (isNew || (keep && !text)) {
          const before = node.text;
          siblingsOf(path).splice(path.at(-1), 1);
          selected = path.length > 1 ? path.slice(0, -1) : null;
          if (!isNew) save({ replay: (tree) => removeIn(tree, path, before) });
        }
        render();
        surface.focus();
        if (meanwhile) refresh();
        return;
      }
      const before = node.text;
      const noteChanged = (node.note ?? "") !== note;
      const changed = node.text !== text || noteChanged;
      node.text = text;
      if (note) node.note = note;
      else delete node.note;
      selected = path;
      const written = (target) => {
        target.text = text;
        if (note) target.note = note;
        else delete target.note;
      };
      const replay = isNew
        ? (tree) => {
            const list = path.length === 1 ? tree : inTree(tree, path.slice(0, -1))?.children;
            if (!list) return false;
            const added = { ...plain([node])[0], children: [] };
            list.splice(Math.min(path.at(-1), list.length), 0, added);
          }
        : (tree) => {
            const target = inTree(tree, path);
            if (!target || target.text !== before) return false;
            written(target);
          };
      // Titre ou note modifiés : relus après l'enregistrement, le serveur les donne mis en forme.
      if (changed || isNew) save({ reload: true, replay });
      else if (meanwhile) refresh();
      render();
      surface.focus();
      then?.();
    };
    input.addEventListener("keydown", (event) => {
      event.stopPropagation();
      if (event.key === "Enter" && !event.shiftKey) (event.preventDefault(), finish(true));
      else if (event.key === "Escape") finish(false);
      else if (event.key === "Tab") (event.preventDefault(), finish(true, () => addChild(selected)));
    });
    input.addEventListener("input", fit);
    input.addEventListener("blur", () => finish(true));
    input.addEventListener("pointerdown", (event) => event.stopPropagation());
    input.addEventListener("dblclick", (event) => event.stopPropagation());
    return input;
  }

  function startEditing(path, isNew = false) {
    selected = path;
    editing = { path, isNew };
    render();
  }

  // --- Ajouter, supprimer ---

  function addRoot(x, y) {
    roots.push({ x: round(x), y: round(y), text: "", children: [] });
    startEditing([roots.length - 1], true);
  }

  function addChild(path) {
    if (!path) return;
    const node = nodeAt(path);
    node.folded = false; // le nouvel enfant doit se voir
    node.children.push({ text: "", children: [] });
    startEditing([...path, node.children.length - 1], true);
  }

  function addSibling(path) {
    if (!path) return;
    if (path.length === 1) {
      // Une racine : la suivante se place sous elle et sa branche.
      const below = Math.max(...[...boxes.values()].filter((b) => b.path[0] === path[0]).map((b) => b.y + b.h));
      roots.splice(path[0] + 1, 0, { x: roots[path[0]].x, y: round(below + ROOT_GAP), text: "", children: [] });
      startEditing([path[0] + 1], true);
      return;
    }
    siblingsOf(path).splice(path.at(-1) + 1, 0, { text: "", children: [] });
    startEditing([...path.slice(0, -1), path.at(-1) + 1], true);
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
    siblingsOf(path).splice(path.at(-1), 1);
    selected = null;
    save({ replay: (tree) => removeIn(tree, path, node.text) });
    render();
    surface.focus();
  }

  // Retire de l'arbre le nœud de ce chemin, s'il porte encore ce titre.
  function removeIn(tree, path, text) {
    const list = path.length === 1 ? tree : inTree(tree, path.slice(0, -1))?.children;
    if (!list || list[path.at(-1)]?.text !== text) return false;
    list.splice(path.at(-1), 1);
  }

  // --- Menu du clic droit : couleur du nœud, et les actions ---

  let menu = null;

  function closeMenu() {
    menu?.remove();
    menu = null;
    document.removeEventListener("keydown", closeOnEscape, true);
  }

  function closeOnEscape(event) {
    if (event.key === "Escape") (event.stopPropagation(), closeMenu(), surface.focus());
  }

  function setColor(path, color) {
    const node = nodeAt(path);
    if ((node.color ?? "") === color) return;
    const paint = (target) => {
      if (color) target.color = color;
      else delete target.color;
    };
    const text = node.text;
    paint(node);
    save({
      replay: (tree) => {
        const target = inTree(tree, path);
        if (!target || target.text !== text) return false;
        paint(target);
      },
    });
    render();
  }

  function openMenu(path, clientX, clientY) {
    closeMenu();
    const action = (label, run, extra = {}) =>
      el("button", { type: "button", role: "menuitem", class: "mindmap-menu-item", ...extra, onclick: () => (closeMenu(), surface.focus(), run()) }, label);
    const current = nodeAt(path).color ?? "";
    menu = el("div", { class: "mindmap-menu", role: "menu", "aria-label": "Nœud" }, [
      el("div", { class: "mindmap-colors" }, [
        ...COLORS.map(([color, label]) =>
          action([el("span", { class: `swatch color-${color}`, "aria-hidden": "true" }), label], () => setColor(path, color), {
            "aria-checked": String(current === color),
          }),
        ),
        action([el("span", { class: "swatch", "aria-hidden": "true" }), "Sans couleur"], () => setColor(path, "")),
      ]),
      el("div", { class: "mindmap-menu-sep", role: "separator" }),
      action(["Ajouter un enfant"], () => addChild(path)),
      action(["Ajouter un frère"], () => addSibling(path)),
      action(["Modifier"], () => startEditing(path)),
      action(["Supprimer"], () => remove(path)),
    ]);
    const rect = surface.getBoundingClientRect();
    Object.assign(menu.style, { left: `${clientX - rect.left}px`, top: `${clientY - rect.top}px` });
    surface.append(menu);
    // Gardé dans la surface, même ouvert près d'un bord.
    const box = menu.getBoundingClientRect();
    if (box.right > rect.right) menu.style.left = `${Math.max(0, rect.width - box.width - 4)}px`;
    if (box.bottom > rect.bottom) menu.style.top = `${Math.max(0, rect.height - box.height - 4)}px`;
    document.addEventListener("keydown", closeOnEscape, true);
    menu.querySelector("button").focus();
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
    const node = nodeAt(path);
    if (!drop && path.length === 1) {
      Object.assign(roots[path[0]], { x: round(dropX), y: round(dropY) });
    } else {
      if (drop && drop.place === "child" && samePath(drop.path, path.slice(0, -1))) return false; // rien ne change
      if (drop && drop.place !== "child" && samePath(drop.path, path)) return false;
      const target = drop && nodeAt(drop.path);
      siblingsOf(path).splice(path.at(-1), 1); // les chemins changent : la cible est retrouvée par elle-même
      const { x, y, ...moved } = node; // une racine qui rejoint un parent n'a plus de place à elle
      if (!drop) {
        roots.push({ ...moved, x: round(dropX), y: round(dropY) });
      } else if (drop.place === "child") {
        target.children.push(moved);
      } else {
        const where = locate(target);
        where.list.splice(where.index + (drop.place === "after" ? 1 : 0), 0, moved);
      }
    }
    selected = null;
    save();
    render();
    return true;
  }

  let gesture = null;
  const pointers = new Map(); // pour le pincement (deux doigts)

  surface.addEventListener("pointerdown", (event) => {
    if (event.target.closest(".mindmap-menu")) return;
    closeMenu();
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

  // La liste (racines, ou enfants d'un parent) qui contient ce nœud, et sa place dans cette liste.
  function locate(target) {
    const search = (list) => {
      const index = list.indexOf(target);
      if (index >= 0) return { list, index };
      for (const node of list) {
        const found = search(node.children);
        if (found) return found;
      }
      return null;
    };
    return search(roots);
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

  // --- Zoom ---

  function zoomTo(scale, centerX, centerY) {
    const next = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, scale));
    view.x = centerX - ((centerX - view.x) * next) / view.scale;
    view.y = centerY - ((centerY - view.y) * next) / view.scale;
    view.scale = next;
    applyView();
  }

  function zoomBy(factor) {
    const rect = surface.getBoundingClientRect();
    zoomTo(view.scale * factor, rect.width / 2, rect.height / 2);
  }

  function fitAll() {
    const all = [...boxes.values()];
    if (!all.length) return;
    const left = Math.min(...all.map((b) => b.x));
    const top = Math.min(...all.map((b) => b.y));
    const right = Math.max(...all.map((b) => b.x + b.w));
    const bottom = Math.max(...all.map((b) => b.y + b.h));
    const rect = surface.getBoundingClientRect();
    const padding = 40;
    view.scale = Math.min(1.5, Math.max(ZOOM_MIN, Math.min((rect.width - 2 * padding) / (right - left), (rect.height - 2 * padding) / (bottom - top))));
    view.x = (rect.width - (right - left) * view.scale) / 2 - left * view.scale;
    view.y = (rect.height - (bottom - top) * view.scale) / 2 - top * view.scale;
    applyView();
  }

  const exportPng = () => exportImage({ nodes, links, boxes, surface, title: loaded.title });

  restoreFolds();
  render();
  applyView();
  if (roots.length) fitAll();
  return { refresh };
}

// --- Export en PNG : les nœuds et les liens sont recopiés, avec leurs styles, dans une image SVG, dessinée sur un
// canevas puis enregistrée en PNG. ---

function exportImage({ nodes, links, boxes, surface, title }) {
  const all = [...boxes.values()];
  if (!all.length) return notify("La carte est vide : rien à exporter.", "error");
  const left = Math.min(...all.map((b) => b.x)) - EXPORT_PADDING;
  const top = Math.min(...all.map((b) => b.y)) - EXPORT_PADDING;
  const width = Math.max(...all.map((b) => b.x + b.w)) + EXPORT_PADDING - left;
  const height = Math.max(...all.map((b) => b.y + b.h)) + EXPORT_PADDING - top;
  const svgNs = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNs, "svg");
  svg.setAttribute("xmlns", svgNs);
  svg.setAttribute("width", width);
  svg.setAttribute("height", height);
  const background = document.createElementNS(svgNs, "rect");
  Object.entries({ width, height, fill: getComputedStyle(surface).backgroundColor }).forEach(([k, v]) => background.setAttribute(k, v));
  const content = document.createElementNS(svgNs, "g");
  content.setAttribute("transform", `translate(${-left} ${-top})`);
  const linkColor = getComputedStyle(links.querySelector("path") ?? links).stroke;
  for (const path of links.querySelectorAll("path")) {
    const copy = path.cloneNode();
    copy.setAttribute("fill", "none");
    copy.setAttribute("stroke", linkColor);
    copy.setAttribute("stroke-width", "1.5");
    content.append(copy);
  }
  const holder = document.createElementNS(svgNs, "foreignObject");
  Object.entries({ x: left, y: top, width, height }).forEach(([k, v]) => holder.setAttribute(k, v));
  const page = document.createElement("div");
  page.setAttribute("xmlns", "http://www.w3.org/1999/xhtml");
  page.style.cssText = `position:relative;width:${width}px;height:${height}px;margin-left:${-left}px;margin-top:${-top}px`;
  for (const node of nodes.querySelectorAll(".mindmap-node")) page.append(withStyles(node));
  for (const button of page.querySelectorAll(".mindmap-fold")) button.remove();
  holder.append(page);
  content.append(holder);
  svg.append(background, content);

  const image = new Image();
  image.onload = () => {
    const canvas = document.createElement("canvas");
    canvas.width = width * EXPORT_SCALE;
    canvas.height = height * EXPORT_SCALE;
    const context = canvas.getContext("2d");
    context.scale(EXPORT_SCALE, EXPORT_SCALE);
    context.drawImage(image, 0, 0);
    canvas.toBlob((blob) => {
      const link = el("a", { href: URL.createObjectURL(blob), download: `${title.replace(/[\\/:*?"<>|]+/g, "-")}.png` });
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    }, "image/png");
  };
  image.onerror = () => notify("L'image n'a pas pu être créée.", "error");
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(svg))}`;
}

// Une copie de l'élément et de ce qu'il contient, chaque élément portant ses styles calculés (l'image n'a pas
// accès à la feuille de style).
function withStyles(element) {
  const copy = element.cloneNode(true);
  const originals = [element, ...element.querySelectorAll("*")];
  const copies = [copy, ...copy.querySelectorAll("*")];
  originals.forEach((original, i) => {
    const computed = getComputedStyle(original);
    copies[i].style.cssText = [...computed].map((name) => `${name}:${computed.getPropertyValue(name)}`).join(";");
  });
  copy.style.transform = "none";
  return copy;
}

function countNodes(node) {
  return 1 + node.children.reduce((sum, child) => sum + countNodes(child), 0);
}

function round(value, digits = 1) {
  return Number(value.toFixed(digits));
}

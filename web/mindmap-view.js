// Carte mentale : l'affichage. Construit la surface, dessine les nœuds d'après l'état (ui), les mesure et les place
// (mise en page : mindmap-layout.js), trace les liens ; le menu du clic droit et la saisie d'un nœud. Chaque geste
// appelle une action (act) de l'écran (mindmap.js), qui change le modèle et enregistre.
//
// ui : { roots, selected, editing, workspace }.

import { el } from "./dom.js";
import { colorLabel } from "./config.js";
import { PROJECT_COLORS } from "./crm-colors.js";
import { renderBlocks } from "./render.js";
import { countNodes, samePath } from "./mindmap-tree.js";
import { layout, levelWidths } from "./mindmap-layout.js";

// Un nœud au moins 2,5 fois plus large que haut : un nœud trop haut est élargi (sa note passe sur moins de lignes),
// tant que ça le rend moins haut et sans dépasser 800 px.
const MIN_RATIO = 2.5;
const MAX_WIDTH = 800;
// Les 10 couleurs de la palette, les mêmes que celles des projets du CRM (crm-colors.js) et que dans Malorean Notes.
const colors = () => Object.keys(PROJECT_COLORS).map((color) => [color, colorLabel(color)]);
// Le style d'un nœud ou d'une pastille de cette couleur : sa valeur, que le CSS décline en bordure, fond et halo.
const colorStyle = (color) => (PROJECT_COLORS[color] ? `--node-color: ${PROJECT_COLORS[color]}` : undefined);

export const shown = (node) => (node.folded ? [] : node.children);

// La surface de la carte : le monde (liens et nœuds, déplacé et zoomé), le message de carte vide, les boutons.
export function createSurface(act) {
  const links = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  links.classList.add("mindmap-links");
  const nodes = el("div", { class: "mindmap-nodes" });
  const world = el("div", { class: "mindmap-world" }, [links, nodes]);
  const empty = el("p", { class: "mindmap-empty" }, ["Double-cliquez pour ajouter une idée."]);
  const toolbar = el("div", { class: "mindmap-toolbar" }, [
    el("button", { type: "button", class: "button", "aria-label": "Zoom arrière", title: "Zoom arrière", onclick: act.zoomOut }, ["−"]),
    el("button", { type: "button", class: "button", "aria-label": "Zoom avant", title: "Zoom avant", onclick: act.zoomIn }, ["+"]),
    el("button", { type: "button", class: "button", "aria-label": "Tout afficher", title: "Tout afficher", onclick: act.fitAll }, ["⤢"]),
    el("button", { type: "button", class: "button", "aria-label": "Exporter en image", title: "Exporter en image (PNG)", onclick: act.exportPng }, ["⬇"]),
  ]);
  const surface = el("div", { class: "mindmap", role: "application", "aria-label": "Carte mentale", tabindex: "0" }, [world, empty, toolbar]);
  return { surface, world, nodes, links, empty };
}

// --- Dessin : les nœuds sont posés, mesurés, élargis à la largeur de leur niveau, puis rangés en colonnes ---

// La boîte d'un nœud, vide : ses classes (racine, choisi, couleur), sa couleur et son niveau, qui donne sa taille.
function nodeElement(node, path, key, selected) {
  const classes = ["mindmap-node", path.length === 1 ? "root" : "", selected ? "selected" : "", node.color ? `color-${node.color}` : ""];
  // Niveau 1 (racine), 2, 3, puis 4 pour tous les niveaux plus profonds.
  return el("div", {
    class: classes.filter(Boolean).join(" "), style: colorStyle(node.color), "data-path": key, "data-level": Math.min(path.length, 4),
  });
}

// Dessine la carte ; rend la place de chaque nœud (clé « 0.1.2 » → { x, y, w, h, path }).
export function drawMap(dom, ui, act) {
  const { nodes, links, empty } = dom;
  nodes.replaceChildren();
  const elements = new Map();
  const draw = (node, path) => {
    const key = path.join(".");
    const element = nodeElement(node, path, key, samePath(path, ui.selected));
    if (node.children.length) element.append(foldButton(node, act));
    if (ui.editing && samePath(path, ui.editing.path)) element.append(textInput(node, act));
    else {
      // Le titre mis en forme (gras, liens…) par le serveur ; à défaut (tout juste saisi), son texte.
      const title = node.title_blocks?.length ? renderBlocks(node.title_blocks, { workspace: ui.workspace }) : [node.text];
      element.append(el("div", { class: "mindmap-title" }, title));
      if (node.note_blocks?.length) element.append(el("div", { class: "mindmap-note" }, renderBlocks(node.note_blocks, { workspace: ui.workspace })));
    }
    nodes.append(element);
    elements.set(key, element);
    shown(node).forEach((child, i) => draw(child, [...path, i]));
  };
  ui.roots.forEach((root, i) => draw(root, [i]));

  // La largeur de chaque niveau, puis chaque nœud à la largeur de son niveau (sa note occupe toute la largeur).
  const levels = levelWidths(elements.keys(), (key) => wantedWidth(elements.get(key)));
  for (const [key, element] of elements) {
    const path = key.split(".");
    element.style.width = `${levels[path[0]][path.length - 1]}px`;
    const note = element.querySelector(".mindmap-note");
    if (note) note.style.maxWidth = "none";
  }
  const size = (key) => ({ w: elements.get(key).offsetWidth, h: elements.get(key).offsetHeight });
  const boxes = layout(ui.roots, { shown, size, levels });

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
  empty.hidden = ui.roots.length > 0;
  return boxes;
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

// Le bouton au bord d'un nœud qui a des enfants : replier ou déplier sa branche.
function foldButton(node, act) {
  const hidden = countNodes(node) - 1;
  const button = el(
    "button",
    { type: "button", class: "mindmap-fold", "aria-label": node.folded ? "Déplier la branche" : "Replier la branche" },
    [node.folded ? `+${hidden}` : "−"],
  );
  button.addEventListener("click", (event) => {
    event.stopPropagation();
    act.toggleFold(node);
  });
  button.addEventListener("dblclick", (event) => event.stopPropagation());
  return button;
}

// Le nœud choisi est marqué sans redessiner la carte : un double-clic doit retrouver le même élément.
export function markSelected(nodes, path) {
  for (const element of nodes.querySelectorAll(".mindmap-node")) {
    element.classList.toggle("selected", samePath(element.dataset.path.split(".").map(Number), path));
  }
}

// --- Saisie du texte d'un nœud : le titre sur la première ligne, la note (facultative) sur les suivantes ---
// Entrée valide, Maj+Entrée ajoute une ligne, Échap annule, Tab valide puis ajoute un enfant ; sortir du champ valide.

function textInput(node, act) {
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
    act.finishEditing(keep, input.value, then);
  };
  input.addEventListener("keydown", (event) => {
    event.stopPropagation();
    if (event.key === "Enter" && !event.shiftKey) (event.preventDefault(), finish(true));
    else if (event.key === "Escape") finish(false);
    else if (event.key === "Tab") (event.preventDefault(), finish(true, act.addChildOfSelected));
  });
  input.addEventListener("input", fit);
  input.addEventListener("blur", () => finish(true));
  input.addEventListener("pointerdown", (event) => event.stopPropagation());
  input.addEventListener("dblclick", (event) => event.stopPropagation());
  return input;
}

// --- Menu du clic droit (ou appui long) : couleur du nœud, et les actions ---

export function createMenu(surface, act) {
  let menu = null;
  const closeOnEscape = (event) => {
    if (event.key === "Escape") (event.stopPropagation(), close(), surface.focus());
  };
  function close() {
    menu?.remove();
    menu = null;
    document.removeEventListener("keydown", closeOnEscape, true);
  }
  function open(path, current, clientX, clientY) {
    close();
    const action = (label, run, extra = {}) =>
      el("button", { type: "button", role: "menuitem", class: "mindmap-menu-item", ...extra, onclick: () => (close(), surface.focus(), run()) }, label);
    menu = el("div", { class: "mindmap-menu", role: "menu", "aria-label": "Nœud" }, [
      el("div", { class: "mindmap-colors" }, [
        ...colors().map(([color, label]) =>
          action([el("span", { class: "swatch colored", style: colorStyle(color), "aria-hidden": "true" }), label], () => act.setColor(path, color), {
            "aria-checked": String(current === color),
          }),
        ),
        action([el("span", { class: "swatch", "aria-hidden": "true" }), "Sans couleur"], () => act.setColor(path, "")),
      ]),
      el("div", { class: "mindmap-menu-sep", role: "separator" }),
      action(["Ajouter un enfant"], () => act.addChild(path)),
      action(["Ajouter un frère"], () => act.addSibling(path)),
      action(["Modifier"], () => act.startEditing(path)),
      action(["Supprimer"], () => act.remove(path)),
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
  return { open, close };
}

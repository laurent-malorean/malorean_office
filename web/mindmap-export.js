// Carte mentale : l'export en image. Les nœuds et les liens affichés sont recopiés, avec leurs styles, dans une image
// SVG, dessinée sur un canevas puis enregistrée en PNG (telle qu'affichée, branches repliées comprises).

import { el } from "./dom.js";
import { notify } from "./notify.js";

const EXPORT_PADDING = 40;
const EXPORT_SCALE = 2; // image deux fois plus fine que l'écran

// --- Export en PNG : les nœuds et les liens sont recopiés, avec leurs styles, dans une image SVG, dessinée sur un
// canevas puis enregistrée en PNG. ---

export function exportImage({ nodes, links, boxes, surface, title }) {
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



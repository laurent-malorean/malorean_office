// Rendu du contenu d'une page : blocs et texte mis en forme.

import { el } from "./dom.js";

// Mises en forme en ligne : une marque = une balise.
const markTags = { bold: "strong", italic: "em" };

export function renderSpans(spans) {
  return spans.map((span) =>
    span.marks.reduce((node, mark) => (markTags[mark] ? el(markTags[mark], {}, [node]) : node), document.createTextNode(span.text)),
  );
}

// Blocs : un type de bloc = une fonction.
// Le titre de la page occupe <h1> : un titre de niveau n dans le contenu devient <h(n+1)>.
const blockRenderers = {
  paragraph: (block) => el("p", { class: "block-paragraph" }, renderSpans(block.spans)),
  heading: (block) => el(`h${block.level + 1}`, { class: `block-heading level-${block.level}` }, renderSpans(block.spans)),
  bullet: renderListItem,
  numbered: renderListItem,
  todo: (block) =>
    el("div", { class: `block-todo${block.checked ? " checked" : ""}` }, [
      el("input", { type: "checkbox", checked: block.checked, disabled: true, "aria-label": block.checked ? "Fait" : "À faire" }),
      el("span", { class: "todo-text" }, renderSpans(block.spans)),
    ]),
  callout: renderCallout,
  quote: (block) => el("blockquote", { class: "block-quote" }, renderSpans(block.spans)),
  code: (block) => el("pre", { class: "block-code" }, [el("code", {}, [block.text])]),
  divider: () => el("hr", { class: "block-divider" }),
};

// Callouts : un type = une icône et un titre par défaut ; la couleur est dans la feuille de style.
const callouts = {
  note: ["✎", "Note"],
  abstract: ["☰", "Résumé"],
  info: ["ℹ", "Info"],
  todo: ["☑", "À faire"],
  tip: ["✦", "Astuce"],
  success: ["✓", "Succès"],
  question: ["?", "Question"],
  warning: ["⚠", "Avertissement"],
  failure: ["✕", "Échec"],
  danger: ["⚡", "Danger"],
  bug: ["🐞", "Bug"],
  example: ["☷", "Exemple"],
  quote: ["❝", "Citation"],
};

function renderCallout(block) {
  const [icon, label] = callouts[block.kind] ?? callouts.note;
  return el("div", { class: `block-callout callout-${block.kind}` }, [
    el("div", { class: "callout-title" }, [
      el("span", { class: "callout-icon", "aria-hidden": "true" }, [icon]),
      el("span", {}, block.title.length ? renderSpans(block.title) : [label]),
    ]),
    ...(block.spans.length ? [el("div", { class: "callout-body" }, renderSpans(block.spans))] : []),
  ]);
}

// Les éléments de liste consécutifs de même type sont regroupés dans une même liste.
const listTags = { bullet: "ul", numbered: "ol" };

function renderListItem(block, ctx) {
  return el("li", { class: `block-${block.type}` }, [
    el("div", { class: "list-text" }, renderSpans(block.spans)),
    ...renderBlocks(block.children, ctx, { nested: true }),
  ]);
}

function renderBlock(block, ctx) {
  const render = blockRenderers[block.type];
  if (!render) {
    console.warn("type de bloc non pris en charge :", block.type);
    return document.createTextNode("");
  }
  return render(block, ctx);
}

// Rend une suite de blocs. Au premier niveau, chaque bloc porte sa position (data-block).
export function renderBlocks(blocks, ctx = {}, { nested = false } = {}) {
  const nodes = [];
  let list = null;
  blocks.forEach((block, index) => {
    const node = renderBlock(block, ctx);
    if (!nested && node.nodeType === Node.ELEMENT_NODE) node.dataset.block = index;
    const listTag = listTags[block.type];
    if (!listTag) {
      list = null;
      nodes.push(node);
      return;
    }
    if (!list || list.tagName.toLowerCase() !== listTag) {
      list = el(listTag, { class: "block-list" });
      nodes.push(list);
    }
    list.append(node);
  });
  return nodes;
}

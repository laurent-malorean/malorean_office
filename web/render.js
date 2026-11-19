// Rendu du contenu d'une page : blocs et texte mis en forme.

import { el, pageHref } from "./dom.js";

// Mises en forme en ligne : une marque = une balise.
const markTags = { bold: "strong", italic: "em", strike: "s", code: "code" };

// Liens : un type de lien = une fonction qui habille le texte.
const linkRenderers = {
  external: (link, node) => el("a", { class: "link-external", href: link.url, target: "_blank", rel: "noopener noreferrer" }, [node]),
  // Un lien vers une page absente ne mène nulle part.
  page: (link, node, ctx) =>
    link.exists
      ? el("a", { class: "link-page", href: pageHref(ctx.workspace, link.page) }, [node])
      : el("span", { class: "link-broken", title: "Cette page n'existe pas ou a été supprimée" }, [node]),
};

export function renderSpans(spans, ctx = {}) {
  return spans.map((span) => {
    const node = span.marks.reduce(
      (inner, mark) => (markTags[mark] ? el(markTags[mark], { class: `mark-${mark}` }, [inner]) : inner),
      document.createTextNode(span.text),
    );
    const render = span.link && linkRenderers[span.link.type];
    return render ? render(span.link, node, ctx) : node;
  });
}

// Blocs : un type de bloc = une fonction.
// Le titre de la page occupe <h1> : un titre de niveau n dans le contenu devient <h(n+1)>.
const blockRenderers = {
  paragraph: (block, ctx) => el("p", { class: "block-paragraph" }, renderSpans(block.spans, ctx)),
  heading: (block, ctx) => el(`h${block.level + 1}`, { class: `block-heading level-${block.level}` }, renderSpans(block.spans, ctx)),
  bullet: renderListItem,
  numbered: renderListItem,
  todo: (block, ctx) =>
    el("div", { class: `block-todo${block.checked ? " checked" : ""}` }, [
      el("input", { type: "checkbox", checked: block.checked, disabled: true, "aria-label": block.checked ? "Fait" : "À faire" }),
      el("span", { class: "todo-text" }, renderSpans(block.spans, ctx)),
    ]),
  callout: renderCallout,
  quote: (block, ctx) => el("blockquote", { class: "block-quote" }, renderSpans(block.spans, ctx)),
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

function renderCallout(block, ctx) {
  const [icon, label] = callouts[block.kind] ?? callouts.note;
  return el("div", { class: `block-callout callout-${block.kind}` }, [
    el("div", { class: "callout-title" }, [
      el("span", { class: "callout-icon", "aria-hidden": "true" }, [icon]),
      el("span", {}, block.title.length ? renderSpans(block.title, ctx) : [label]),
    ]),
    ...(block.spans.length ? [el("div", { class: "callout-body" }, renderSpans(block.spans, ctx))] : []),
  ]);
}

// Les éléments de liste consécutifs de même type sont regroupés dans une même liste.
const listTags = { bullet: "ul", numbered: "ol" };

function renderListItem(block, ctx) {
  return el("li", { class: `block-${block.type}` }, [
    el("div", { class: "list-text" }, renderSpans(block.spans, ctx)),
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

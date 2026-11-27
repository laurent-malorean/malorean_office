// Rendu du contenu d'une page : blocs et texte mis en forme.

import { pageUrl } from "./api-client.js";
import { isImage, showImage } from "./attachments.js";
import { calloutIcons } from "./callout-icons.js";
import { groupColumns } from "./column-groups.js";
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
  // Pièce jointe : s'ouvre dans un nouvel onglet (ou se télécharge, selon son type).
  file: (link, node, ctx) =>
    link.exists
      ? el("a", { class: "link-file", href: fileHref(ctx.workspace, link.path), target: "_blank", rel: "noopener" }, [node])
      : el("span", { class: "link-broken", title: "Ce fichier n'existe pas ou a été supprimé" }, [node]),
};

function fileHref(workspace, path) {
  return `/api${pageUrl(workspace, "files", path)}`;
}

// Un paragraphe fait d'un seul lien vers un fichier est un bloc « pièce jointe ».
function isAttachment(block) {
  return block.spans.length === 1 && block.spans[0].link?.type === "file";
}

// Le bloc d'une image (qui existe) l'affiche ; un clic la montre en grand.
function isImageBlock(block) {
  return isAttachment(block) && block.spans[0].link.exists && isImage(block.spans[0].link.path);
}

function renderImage(span, ctx) {
  const src = fileHref(ctx.workspace, span.link.path);
  return el("figure", { class: "block-image" }, [
    el("button", { type: "button", class: "image-open", title: "Voir en grand", onclick: () => showImage(src, span.text) }, [
      el("img", { src, alt: span.text, loading: "lazy" }),
    ]),
  ]);
}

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
  paragraph: (block, ctx) =>
    isImageBlock(block)
      ? renderImage(block.spans[0], ctx)
      : el("p", { class: `block-paragraph${isAttachment(block) ? " block-attachment" : ""}` }, renderSpans(block.spans, ctx)),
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
  table: renderTable,
  // Un repère de colonnes hors de colonnes (ou ouvrant/fermant des colonnes) : une ligne discrète, modifiable.
  columns: (block) => el("div", { class: `block-columns-mark role-${block.role}` }, [columnsMarkLabel[block.role](block)]),
  // Adresses de liens écrites à part : gardées dans la page, jamais affichées (comme dans Obsidian).
  definitions: () => el("div", { class: "block-definitions", hidden: true }),
};

// Tableau de texte : l'alignement de chaque colonne (gauche, centre, droite) vient du Markdown.
function renderTable(block, ctx) {
  const cell = (tag, spans, column) =>
    el(tag, { style: block.aligns[column] ? `text-align: ${block.aligns[column]}` : null }, renderSpans(spans, ctx));
  const row = (tag) => (cells) => el("tr", {}, cells.map((spans, column) => cell(tag, spans, column)));
  return el("div", { class: "block-table-scroll" }, [
    el("table", { class: "block-table" }, [
      el("thead", {}, [row("th")(block.header)]),
      el("tbody", {}, block.rows.map(row("td"))),
    ]),
  ]);
}

const columnsMarkLabel = {
  start: () => "Colonnes",
  column: (block) => block.title || "Colonne",
  end: () => "Fin des colonnes",
};

// Callouts : même structure, mêmes icônes et mêmes couleurs que dans Obsidian (couleurs dans la feuille de style).
function svgIcon(markup) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [name, value] of Object.entries({ viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": "2", "stroke-linecap": "round", "stroke-linejoin": "round", class: "svg-icon", "aria-hidden": "true" })) {
    svg.setAttribute(name, value);
  }
  svg.innerHTML = markup; // contenu fixe, livré avec le wiki
  return svg;
}

function renderCallout(block, ctx) {
  const foldable = block.folded !== null && block.folded !== undefined;
  const title = el("div", { class: "callout-title" }, [
    el("div", { class: "callout-icon" }, [svgIcon(calloutIcons[block.kind] ?? calloutIcons.note)]),
    el("div", { class: "callout-title-inner" }, renderSpans(block.title, ctx)),
    ...(foldable ? [el("div", { class: "callout-fold" }, [svgIcon(calloutIcons.fold)])] : []),
  ]);
  const callout = el("div", { class: `block-callout callout${block.folded ? " is-collapsed" : ""}`, "data-callout": block.kind }, [
    title,
    el("div", { class: "callout-content" }, renderBlocks(block.blocks, ctx, { nested: true })),
  ]);
  if (foldable) {
    callout.dataset.calloutFold = block.folded ? "-" : "+";
    title.addEventListener("click", () => callout.classList.toggle("is-collapsed"));
  }
  return callout;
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

// Un bloc, avec sa position dans la page au premier niveau (data-block).
function blockNode({ block, index }, ctx, nested) {
  const node = renderBlock(block, ctx);
  if (!nested && node.nodeType === Node.ELEMENT_NODE) node.dataset.block = index;
  return node;
}

// Des colonnes : l'ouverture, les blocs avant la première colonne, puis les colonnes côte à côte, puis la fin.
function renderColumns({ start, before, columns, end }, ctx) {
  const title = (marker) => {
    const node = blockNode(marker, ctx, false);
    node.classList.add("block-column-title");
    return node;
  };
  return el("section", { class: "block-columns" }, [
    blockNode(start, ctx, false),
    ...renderItems(before, ctx, false),
    el("div", { class: "columns-row" }, columns.map(({ marker, items }) =>
      el("div", { class: "block-column" }, [title(marker), ...renderItems(items, ctx, false)]),
    )),
    ...(end ? [blockNode(end, ctx, false)] : []),
  ]);
}

// Rend des éléments { block, index } ou { columns } ; les éléments de liste consécutifs de même type vont dans une même liste.
function renderItems(items, ctx, nested) {
  const nodes = [];
  let list = null;
  for (const item of items) {
    if (item.columns) {
      list = null;
      nodes.push(renderColumns(item.columns, ctx));
      continue;
    }
    const node = blockNode(item, ctx, nested);
    const listTag = listTags[item.block.type];
    if (!listTag) {
      list = null;
      nodes.push(node);
      continue;
    }
    if (!list || list.tagName.toLowerCase() !== listTag) {
      list = el(listTag, { class: "block-list" });
      nodes.push(list);
    }
    list.append(node);
  }
  return nodes;
}

// Rend une suite de blocs. Au premier niveau, chaque bloc porte sa position (data-block) et les colonnes sont groupées.
export function renderBlocks(blocks, ctx = {}, { nested = false } = {}) {
  const items = nested ? blocks.map((block, index) => ({ block, index })) : groupColumns(blocks);
  return renderItems(items, ctx, nested);
}

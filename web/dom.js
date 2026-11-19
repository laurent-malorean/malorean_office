// Petits outils DOM partagés.

export const $ = (id) => document.getElementById(id);

export function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children);
  return node;
}

export function pageHref(workspace, pageId) {
  return `#/${encodeURIComponent(workspace)}/${pageId.split("/").map(encodeURIComponent).join("/")}`;
}

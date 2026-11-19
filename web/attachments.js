// Pièces jointes : une image (reconnue à son extension, comme côté serveur) s'affiche dans la page.

import { el } from "./dom.js";

const IMAGE_EXTENSIONS = new Set([".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"]);

export function isImage(path) {
  const name = path.split("/").pop();
  const dot = name.lastIndexOf(".");
  return dot > 0 && IMAGE_EXTENSIONS.has(name.slice(dot).toLowerCase());
}

// Une image vue en grand, par-dessus la page : un clic ou Échap la ferme.
export function showImage(src, alt) {
  const viewer = el("div", { class: "image-viewer", role: "dialog", "aria-label": alt }, [el("img", { src, alt })]);
  const close = () => (viewer.remove(), document.removeEventListener("keydown", onKey));
  const onKey = (event) => event.key === "Escape" && close();
  viewer.addEventListener("click", close);
  document.addEventListener("keydown", onKey);
  document.body.append(viewer);
}

// Message bref en bas de l'écran.

import { el } from "./dom.js";

let zone = null;

export function notify(message, kind = "info") {
  zone ??= document.body.appendChild(el("div", { class: "toasts", role: "status", "aria-live": "polite" }));
  const toast = el("div", { class: `toast ${kind}` }, [message]);
  zone.append(toast);
  setTimeout(() => toast.remove(), kind === "error" ? 6000 : 3000);
}

// L'affichage du hors connexion : la liste des pages gardées sous l'arbre, et la copie d'une page, en lecture seule.

import { el, pageHref } from "./dom.js";
import { renderBlocks } from "./render.js";

// Le chemin d'une copie : #/<workspace>/:hors-connexion/<page>.
export const OFFLINE = ":hors-connexion";
export const copyHref = (workspace, pageId) => pageHref(workspace, `${OFFLINE}/${pageId}`);

const dateFormat = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" });

// Sous l'arbre : chaque page gardée mène à sa copie ; la croix la retire de l'appareil.
export function renderOfflineList(list, copies, { onRemove }) {
  list.replaceChildren(
    ...(copies.length
      ? copies.map((copy) =>
          el("li", { class: `offline-item${copy.missing ? " missing" : ""}` }, [
            el("a", { class: "offline-link", href: copyHref(copy.workspace, copy.id), title: copy.missing ? "Introuvable à la dernière mise à jour" : copy.title }, [
              copy.title,
              ...(copy.missing ? [el("span", { class: "offline-missing-tag" }, [" (introuvable)"])] : []),
            ]),
            el("button", {
              type: "button",
              class: "offline-remove",
              "aria-label": `Retirer ${copy.title} du hors connexion`,
              title: "Retirer du hors connexion",
              onclick: () => onRemove(copy),
            }, ["×"]),
          ]),
        )
      : [el("li", { class: "offline-empty" }, ["Aucune page."])]),
  );
}

// La copie d'une page : un bandeau (date, lecture seule), son titre, son contenu. available : les pages gardées du
// workspace, vers lesquelles ses liens mènent ; online : sans réseau, un lien vers une autre page ou un fichier ne
// mène nulle part.
export function renderCopy(content, copy, { available, online }) {
  const date = dateFormat.format(new Date(copy.savedAt));
  const banner = el("div", { class: "offline-banner", role: "status" }, [
    online ? `Copie hors connexion du ${date}, en lecture seule.` : `Hors connexion : copie du ${date}, en lecture seule.`,
    ...(copy.missing ? [" Cette page était introuvable à la dernière mise à jour."] : []),
    ...(online && !copy.missing ? [" ", el("a", { href: pageHref(copy.workspace, copy.id) }, ["Ouvrir la page"])] : []),
  ]);
  const page = copy.page;
  const blocks = el("div", { class: "blocks read-only" }, renderBlocks(page.blocks, { workspace: copy.workspace, page }));
  const children = el("div", { class: "children" }, (page.unlinked_children ?? []).map((p) =>
    el("p", { class: "block-paragraph" }, [el("a", { class: "link-page", href: pageHref(copy.workspace, p.id) }, [p.title])]),
  ));
  content.replaceChildren(banner, el("h1", { class: "page-title" }, [page.title]), blocks, children);
  for (const link of content.querySelectorAll("a.link-page")) {
    const target = pageOf(link, copy.workspace);
    if (available.has(target)) link.setAttribute("href", copyHref(copy.workspace, target));
    else if (!online) unreachable(link, "Cette page n'est pas disponible hors connexion");
  }
  if (!online) for (const link of content.querySelectorAll("a.link-file")) unreachable(link, "Ce fichier n'est pas disponible hors connexion");
}

// Sans réseau, une page qui n'est pas gardée : on le dit.
export function renderNotAvailable(content) {
  content.replaceChildren(
    el("div", { class: "offline-banner", role: "status" }, ["Hors connexion."]),
    el("h1", {}, ["Page non disponible"]),
    el("p", {}, ["Cette page n'est pas disponible hors connexion. Les pages gardées sur cet appareil sont listées sous l'arbre."]),
  );
}

// L'identifiant de la page d'un lien « #/<workspace>/<page> ».
function pageOf(link, workspace) {
  const prefix = `#/${encodeURIComponent(workspace)}/`;
  return link.getAttribute("href").slice(prefix.length).split("/").map(decodeURIComponent).join("/");
}

function unreachable(link, why) {
  link.replaceWith(el("span", { class: "link-offline-missing", title: why }, [...link.childNodes]));
}

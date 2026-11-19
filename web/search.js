// Recherche dans le workspace courant, depuis la barre latérale.

import { workspaceUrl } from "./api-client.js";
import { $, el, pageHref } from "./dom.js";

const input = $("search");
const results = $("search-results");
const tree = $("tree");
let workspace = null;
let api = null;
let timer = null;
let sequence = 0;

// Le texte d'un résultat, les mots cherchés mis en évidence : le serveur l'a découpé (la règle de recherche, sans
// majuscules ni accents, reste la sienne).
function highlight(parts) {
  return parts.map((part) => (part.mark ? el("mark", {}, [part.text]) : document.createTextNode(part.text)));
}

function show(open) {
  results.hidden = !open;
  tree.hidden = open;
}

export function clearSearch() {
  input.value = "";
  sequence++;
  show(false);
}

async function run(query) {
  const current = ++sequence; // une réponse encore attendue ne s'affichera pas
  if (!query.trim() || !workspace) return show(false);
  let found;
  try {
    found = await api(workspaceUrl(workspace, `search?q=${encodeURIComponent(query)}`));
  } catch {
    found = null;
  }
  if (current !== sequence) return; // une frappe plus récente a pris le relais, réponse ou échec
  if (!found) return show(false);
  results.replaceChildren(
    ...(found.length
      ? found.map((r) =>
          el("a", { class: "search-result", role: "option", href: pageHref(workspace, r.id) }, [
            el("span", { class: "search-title" }, highlight(r.title_parts)),
            ...(r.snippet ? [el("span", { class: "search-snippet" }, highlight(r.snippet_parts))] : []),
          ]),
        )
      : [el("p", { class: "search-empty" }, ["Aucun résultat."])]),
  );
  show(true);
}

export function initSearch(apiCall) {
  api = apiCall;
  const mac = /Mac|iPhone|iPad/.test(navigator.platform);
  document.querySelector(".search-key").textContent = mac ? "⌘K" : "Ctrl K";
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => run(input.value), 150);
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      clearSearch();
      input.blur();
    } else if (event.key === "Enter") {
      results.querySelector(".search-result")?.click();
    }
  });
  document.addEventListener("keydown", (event) => {
    // Déjà traité ailleurs (⌘K fait un lien dans un bloc en cours de saisie).
    if (event.defaultPrevented) return;
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      input.focus();
      input.select();
    }
  });
}

// Appelé à chaque navigation : la recherche porte sur le workspace affiché.
export function setSearchWorkspace(name) {
  if (name !== workspace) clearSearch();
  workspace = name;
}

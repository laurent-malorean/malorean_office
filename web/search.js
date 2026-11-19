// Recherche dans le workspace courant, depuis la barre latérale.

import { $, el, pageHref } from "./dom.js";

const input = $("search");
const results = $("search-results");
const tree = $("tree");
let workspace = null;
let api = null;
let timer = null;
let sequence = 0;

// Même règle que le serveur : minuscules sans accents, caractère par caractère.
// La longueur est conservée (emoji compris) pour que les positions trouvées tombent juste dans le texte d'origine.
function normalize(text) {
  return [...text]
    .map((c) => {
      const plain = [...c.normalize("NFD")][0].toLowerCase();
      return plain.length === c.length ? plain : c;
    })
    .join("");
}

// Met en évidence les mots cherchés dans un texte.
function highlight(text, words) {
  const normalized = normalize(text);
  const marks = new Array(text.length).fill(false);
  for (const word of words) {
    for (let i = normalized.indexOf(word); i !== -1; i = normalized.indexOf(word, i + 1)) marks.fill(true, i, i + word.length);
  }
  const nodes = [];
  let start = 0;
  for (let i = 1; i <= text.length; i++) {
    if (i === text.length || marks[i] !== marks[start]) {
      const part = text.slice(start, i);
      nodes.push(marks[start] ? el("mark", {}, [part]) : document.createTextNode(part));
      start = i;
    }
  }
  return nodes;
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
  const words = normalize(query).split(/\s+/).filter(Boolean);
  const current = ++sequence; // une réponse encore attendue ne s'affichera pas
  if (!words.length || !workspace) return show(false);
  let found;
  try {
    found = await api(`/workspaces/${encodeURIComponent(workspace)}/search?q=${encodeURIComponent(query)}`);
  } catch {
    found = null;
  }
  if (current !== sequence) return; // une frappe plus récente a pris le relais, réponse ou échec
  if (!found) return show(false);
  results.replaceChildren(
    ...(found.length
      ? found.map((r) =>
          el("a", { class: "search-result", role: "option", href: pageHref(workspace, r.id) }, [
            el("span", { class: "search-title" }, highlight(r.title, words)),
            ...(r.snippet ? [el("span", { class: "search-snippet" }, highlight(r.snippet, words))] : []),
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

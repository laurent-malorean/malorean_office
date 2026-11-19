// Kanban : les filtres au-dessus des colonnes, la recherche d'une carte et un bouton par tag du tableau (cumulables : une
// carte reste visible si elle porte au moins un des tags cochés). Ils s'ajoutent.

import { boardTags, keptTags } from "./kanban-board.js";
import { tagChip } from "./kanban-view.js";
import { el } from "./dom.js";
import { searchBox } from "./search-box.js";
import { toggled } from "./selection.js";

// onChange() : les filtres ont changé, le tableau se redessine.
export function kanbanFilter({ onChange }) {
  let selected = new Set(); // les tags cochés (aucun : toutes les cartes)
  const search = searchBox("une carte", onChange);
  const tagRow = el("div", { class: "kanban-tag-filter", role: "group", "aria-label": "Filtrer les cartes par tag" });

  return {
    el: el("div", { class: "kanban-find" }, [search, tagRow]),
    query: () => search.value,
    tags: () => selected,
    // Un filtre cache des cartes : on ne les glisse pas, la place où les lâcher serait fausse.
    active: () => search.value.trim() !== "" || selected.size > 0,
    // Les boutons de tag suivent les tags du tableau.
    draw(columns) {
      selected = keptTags(selected, columns);
      const names = boardTags(columns);
      tagRow.hidden = names.length === 0;
      tagRow.replaceChildren(...names.map((name) =>
        tagChip(name, { pressed: selected.has(name), onclick: () => ((selected = toggled(selected, name)), onChange()) })));
    },
  };
}

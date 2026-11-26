// CRM : l'onglet « Projets ». Un projet : un nom et une couleur parmi 20, jamais deux fois la même dans le CRM. On en crée
// (la couleur est la première libre), on le renomme, on change sa couleur dans une palette où les couleurs prises sont
// grisées, on le supprime (ses actions passent à « Sans projet »). Chaque ligne dit ses actions en cours et en retard.

import { pageUrl } from "./api-client.js";
import { el } from "./dom.js";
import { confirmDialog } from "./confirm.js";
import { projectColorLabel, projectStyle } from "./crm-colors.js";
import { colorPalette } from "./crm-palette.js";
import { unfoldButton } from "./crm-cards.js";
import { actionTags, filterByTags, lateCount, openByUrgency, openCount } from "./crm-model.js";
import { today } from "./dates.js";
import { actionItems, nameInput, send, tagsEditor } from "./crm-parts.js";
import { tagFilter } from "./crm-filters.js";

// Le nom d'un projet, modifiable en place : Entrée ou la sortie du champ l'enregistre, Échap l'abandonne.
function nameField(project, rename) {
  const name = el("input", { class: "crm-input crm-project-name", type: "text", value: project.title, "aria-label": `Renommer ${project.title}` });
  name.addEventListener("keydown", (event) => {
    if (event.key === "Enter") name.blur();
    if (event.key === "Escape") ((name.value = project.title), name.blur());
  });
  name.addEventListener("change", () => name.value.trim() && name.value.trim() !== project.title && rename(name.value));
  return name;
}

// Les 10 couleurs, toutes choisissables (un autre projet peut avoir la même). pick(couleur) : la choisir.
const palette = (project, pick) => colorPalette({ label: `Couleurs pour ${project.title}`, chosen: project.color, pick, className: "crm-project-palette" });

// Supprimer un projet après confirmation : ses actions passent à « Sans projet » ; remove() le supprime.
async function confirmProjectRemoval(project, actions, remove) {
  const effect = actions ? ` Ses ${actions} action${actions > 1 ? "s" : ""} passeront à « Sans projet » (elles ne sont pas supprimées).` : "";
  const confirmed = await confirmDialog({ title: "Supprimer ce projet ?", message: `« ${project.title} » sera supprimé.${effect}`, confirm: "Supprimer" });
  if (confirmed) await remove();
}

// Rend le panneau (rows, et le bouton « Nouveau projet » avec son champ), et render(crm) pour le redessiner.
// onShow(projet) : ouvre le Kanban filtré sur ce projet ; openAction(action) : ouvre la fenêtre d'une action.
export function projectsPanel({ api, workspace, pageId, reload, onShow, openAction }) {
  const rows = el("div", { class: "crm-projects" });
  const newProject = nameInput({
    workspace, button: "Nouveau projet", label: "Nom du nouveau projet", navigate: false, onCreated: reload,
    create: (title) => api(pageUrl(workspace, "crm-projects", pageId), { method: "POST", body: { title } }), created: (title) => `« ${title} » ajouté au CRM.`,
  });
  let crm = null, paletteOf = null; // le CRM lu ; le projet dont la palette est ouverte
  const unfolded = new Set(); // les projets dépliés sur leurs actions en cours (gardés quand la page est relue)

  const url = (project) => pageUrl(workspace, "crm-project", project.id);
  const change = (project, body, message) => send(() => api(url(project), { method: "PUT", body: { version: project.version, ...body } }), message, reload);
  const saveTags = (project, tags) => send(() => api(pageUrl(workspace, "crm-tags", project.id), { method: "PUT", body: { tags, version: project.version } }), null, reload);
  const tagFilters = tagFilter(() => draw(), "projets");
  const tagRow = el("div", { class: "crm-tab-tags" });

  function draw() {
    const shown = filterByTags(crm.projects, tagFilters.ticked());
    tagRow.replaceChildren(...tagFilters.row(crm.projects));
    rows.replaceChildren(...(shown.length ? shown.map(projectRow) : [el("p", { class: "crm-empty" }, [crm.projects.length ? "Aucun projet ne correspond." : "Aucun projet pour l'instant."])]));
  }

  function projectRow(project) {
    const mine = crm.actions.filter((a) => a.project_id === project.id);
    const late = lateCount(mine, today());
    const isUnfolded = unfolded.has(project.id);
    const fold = () => (isUnfolded ? unfolded.delete(project.id) : unfolded.add(project.id), draw());
    const swatch = el("button", {
      type: "button", class: "crm-swatch", style: projectStyle(project.color),
      "aria-label": `Couleur de ${project.title} : ${projectColorLabel(project.color)}`, "aria-expanded": String(paletteOf === project.id),
      onclick: () => ((paletteOf = paletteOf === project.id ? null : project.id), draw()),
    });
    return el("div", { class: "crm-project" }, [
      el("div", { class: "crm-project-row" }, [
        unfoldButton(isUnfolded, project.title, fold),
        swatch,
        nameField(project, (title) => change(project, { title }, "Projet renommé.")),
        el("button", { type: "button", class: "crm-project-show", "aria-label": `Voir les actions de ${project.title}`, onclick: () => onShow(project) }, [
          el("span", { class: "crm-project-open" }, [`${openCount(mine)} en cours`]),
          ...(late ? [el("span", { class: "crm-project-late" }, [`${late} en retard`])] : []),
        ]),
        el("button", { type: "button", class: "button danger crm-project-remove", "aria-label": `Supprimer ${project.title}`, onclick: () => confirmRemove(project, mine.length) }, ["Supprimer"]),
      ]),
      tagsEditor({ tags: project.tags ?? [], known: actionTags([...crm.actions, ...crm.projects]), save: (tags) => saveTags(project, tags) }),
      ...(paletteOf === project.id ? [palette(project, (color) => ((paletteOf = null), change(project, { color }, "Couleur changée.")))] : []),
      ...(isUnfolded ? [el("div", { class: "crm-project-actions" }, [actionItems(openByUrgency(mine), openAction, "Aucune action en cours.", { withPerson: true })])] : []),
    ]);
  }

  const confirmRemove = (project, actions) => confirmProjectRemoval(project, actions, () => send(() => api(url(project), { method: "DELETE" }), `« ${project.title} » est dans la corbeille.`, reload));

  return {
    toolbar: newProject.button,
    row: newProject.row,
    tagRow,
    rows,
    render: (next) => ((crm = next), draw()),
    busy: () => newProject.open() || rows.contains(document.activeElement) && document.activeElement.matches("input"),
  };
}

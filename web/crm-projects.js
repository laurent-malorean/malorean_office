// CRM : l'onglet « Projets ». Un projet : un nom et une couleur parmi 20, jamais deux fois la même dans le CRM. On en crée
// (la couleur est la première libre), on le renomme, on change sa couleur dans une palette où les couleurs prises sont
// grisées, on le supprime (ses actions passent à « Sans projet »). Chaque ligne dit ses actions en cours et en retard.

import { pageUrl } from "./api-client.js";
import { el } from "./dom.js";
import { confirmDialog } from "./confirm.js";
import { PROJECT_COLORS, colorLabel, projectStyle } from "./crm-colors.js";
import { lateCount, openByUrgency, openCount, today } from "./crm-model.js";
import { actionItems, nameInput, send } from "./crm-parts.js";

// Rend le panneau (rows, et le bouton « Nouveau projet » avec son champ), et render(crm) pour le redessiner.
// onShow(projet) : ouvre le Kanban filtré sur ce projet ; openAction(action) : ouvre la fenêtre d'une action.
export function projectsPanel({ api, workspace, pageId, reload, onShow, openAction }) {
  const rows = el("div", { class: "crm-projects" });
  const newProject = nameInput({
    workspace, button: "Nouveau projet", label: "Nom du nouveau projet", navigate: false, onCreated: reload,
    create: (title) => api(pageUrl(workspace, "crm-projects", pageId), { method: "POST", body: { title } }),
    created: (title) => `« ${title} » ajouté au CRM.`,
  });
  let crm = null;
  const unfolded = new Set(); // les projets dépliés sur leurs actions en cours (gardés quand la page est relue)
  let paletteOf = null; // le projet dont la palette est ouverte

  const url = (project) => pageUrl(workspace, "crm-project", project.id);
  const change = (project, body, message) => send(() => api(url(project), { method: "PUT", body: { version: project.version, ...body } }), message, reload);

  function draw() {
    const day = today();
    rows.replaceChildren(...(crm.projects.length ? crm.projects.map((p) => projectRow(p, day)) : [el("p", { class: "crm-empty" }, ["Aucun projet pour l'instant."])]));
  }

  function projectRow(project, day) {
    const mine = crm.actions.filter((a) => a.project_id === project.id);
    const late = lateCount(mine, day);
    const swatch = el("button", {
      type: "button", class: "crm-swatch", style: projectStyle(project.color),
      "aria-label": `Couleur de ${project.title} : ${colorLabel(project.color)}`, "aria-expanded": String(paletteOf === project.id),
      onclick: () => ((paletteOf = paletteOf === project.id ? null : project.id), draw()),
    });
    const name = el("input", { class: "crm-input crm-project-name", type: "text", value: project.title, "aria-label": `Renommer ${project.title}` });
    name.addEventListener("keydown", (event) => {
      if (event.key === "Enter") name.blur();
      if (event.key === "Escape") ((name.value = project.title), name.blur());
    });
    name.addEventListener("change", () => name.value.trim() && name.value.trim() !== project.title && change(project, { title: name.value }, "Projet renommé."));
    const remove = el("button", { type: "button", class: "button danger crm-project-remove", "aria-label": `Supprimer ${project.title}`, onclick: () => confirmRemove(project, mine.length) }, ["Supprimer"]);
    const isUnfolded = unfolded.has(project.id);
    const fold = () => (isUnfolded ? unfolded.delete(project.id) : unfolded.add(project.id), draw());
    return el("div", { class: "crm-project" }, [
      el("div", { class: "crm-project-row" }, [
        el("button", { type: "button", class: "crm-unfold", "aria-expanded": String(isUnfolded), "aria-label": `${isUnfolded ? "Replier" : "Déplier"} ${project.title}`, onclick: fold }, [isUnfolded ? "▾" : "▸"]),
        swatch,
        name,
        el("button", { type: "button", class: "crm-project-show", "aria-label": `Voir les actions de ${project.title}`, onclick: () => onShow(project) }, [
          el("span", { class: "crm-project-open" }, [`${openCount(mine)} en cours`]),
          ...(late ? [el("span", { class: "crm-project-late" }, [`${late} en retard`])] : []),
        ]),
        remove,
      ]),
      ...(paletteOf === project.id ? [palette(project)] : []),
      ...(isUnfolded ? [el("div", { class: "crm-project-actions" }, [actionItems(openByUrgency(mine), openAction, "Aucune action en cours.")])] : []),
    ]);
  }

  // Les 20 couleurs : celles d'un autre projet du CRM sont grisées, et disent qui les a.
  function palette(project) {
    const taken = new Map(crm.projects.filter((p) => p.id !== project.id).map((p) => [p.color, p.title]));
    return el("div", { class: "crm-palette", role: "group", "aria-label": `Couleurs pour ${project.title}` },
      crm.colors.map((color) =>
        el("button", {
          type: "button", class: "crm-palette-color", style: `background: ${PROJECT_COLORS[color]}`, "aria-label": colorLabel(color),
          "aria-pressed": String(color === project.color), disabled: taken.has(color),
          title: taken.has(color) ? `Prise par « ${taken.get(color)} »` : colorLabel(color),
          onclick: () => ((paletteOf = null), change(project, { color }, "Couleur changée.")),
        }),
      ),
    );
  }

  async function confirmRemove(project, actions) {
    const effect = actions ? ` Ses ${actions} action${actions > 1 ? "s" : ""} passeront à « Sans projet » (elles ne sont pas supprimées).` : "";
    const confirmed = await confirmDialog({ title: "Supprimer ce projet ?", message: `« ${project.title} » sera supprimé.${effect}`, confirm: "Supprimer" });
    if (confirmed) await send(() => api(url(project), { method: "DELETE" }), `« ${project.title} » est dans la corbeille.`, reload);
  }

  return {
    toolbar: newProject.button,
    row: newProject.row,
    rows,
    render: (next) => ((crm = next), draw()),
    busy: () => newProject.open() || rows.contains(document.activeElement) && document.activeElement.matches("input"),
  };
}

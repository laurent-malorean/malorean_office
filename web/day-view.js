// Ma journée : les actions en retard et à faire aujourd'hui de tous les CRM du workspace, regroupées par CRM.

import { workspaceUrl } from "./api-client.js";
import { actionItems } from "./crm-parts.js";
import { el, pageHref } from "./dom.js";
import { hideOutline } from "./outline.js";
import { breadcrumb, content, dayLink, hidePageButtons } from "./shell.js";

export const DAY = ":ma-journee";

export async function renderDay(api, workspace) {
  const day = await api(workspaceUrl(workspace, "my-day"));
  document.title = "Ma journée";
  hidePageButtons();
  hideOutline();
  dayLink.classList.add("current");
  breadcrumb.replaceChildren(el("span", { class: "crumb current" }, ["Ma journée"]));
  // Un clic sur une action ouvre son CRM (la fenêtre de l'action y est).
  content.replaceChildren(
    el("h1", {}, ["Ma journée"]),
    ...(day.crms.length
      ? day.crms.map((crm) => el("section", { class: "day-crm" }, [
          el("h2", { class: "day-crm-title" }, [el("a", { href: pageHref(workspace, crm.id) }, [crm.title])]),
          el("div", { class: "day-list" }, [actionItems(crm.actions.map(asAction), () => (location.hash = pageHref(workspace, crm.id)), "")]),
        ]))
      : [el("p", { class: "day-empty" }, ["Rien en retard, rien à faire aujourd'hui."])]),
  );
}

// La ligne d'une action dit aussi ses personnes.
const asAction = (a) => ({ ...a, title: a.persons.length ? `${a.title} (${a.persons.map((p) => p.title).join(", ")})` : a.title });

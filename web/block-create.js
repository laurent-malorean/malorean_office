// Éditeur de blocs : ce qui se crée à l'endroit d'un bloc. Une page enfant (page, carte mentale, tableau Kanban, CRM),
// dont le lien apparaît à cet endroit, puis qu'on ouvre ; une pièce jointe ; une page faite d'un PDF (« /pdf »).
//
// ctx : { api, workspace, page() (la page affichée), insertEditorAt(position, élément), setEditor(éditeur ou null),
// show(page) (la redessiner), send(action) (une opération sur un bloc, block-edits.js) }.

import { pageUrl } from "./api-client.js";
import { nextMonth } from "./block-model.js";
import { el, pageHref } from "./dom.js";
import { notify } from "./notify.js";

const NEW_PAGE = {
  page: { route: "children", icon: "📄", label: "Titre de la nouvelle page", created: "Page" },
  mindmap: { route: "mindmaps", icon: "🧠", label: "Nom de la carte mentale", created: "Carte mentale" },
  kanban: { route: "kanbans", icon: "▦", label: "Nom du tableau", created: "Tableau" },
  crm: { route: "crms", icon: "👥", label: "Nom du CRM", created: "CRM" },
  // Le planning d'un mois : on choisit le mois (« AAAA-MM »), le titre de la page en découle.
  monthly: { route: "monthly-plans", icon: "🗓", label: "Mois du planning", created: "Planning", field: "month", input: () => ({ type: "month", value: nextMonth() }) },
};

export function blockCreation(ctx) {
  const { api, workspace } = ctx;

  async function createPage(position, title, kind = "page") {
    try {
      const child = await api(pageUrl(workspace, NEW_PAGE[kind].route, ctx.page().id), {
        method: "POST",
        body: { [NEW_PAGE[kind].field ?? "title"]: title, position, version: ctx.page().version },
      });
      ctx.setEditor(null);
      notify(`${NEW_PAGE[kind].created} « ${child.title} » créée.`);
      location.hash = pageHref(workspace, child.id);
      return true;
    } catch (error) {
      notify(error.message, "error");
      return false;
    }
  }

  // Le fichier choisi est envoyé, et son bloc apparaît à cet endroit.
  async function uploadFile(position, file, version = ctx.page().version) {
    const query = new URLSearchParams({ name: file.name, position, version });
    notify(`Envoi de « ${file.name} »…`);
    try {
      await api(`${pageUrl(workspace, "attachments", ctx.page().id)}?${query}`, { method: "POST", file });
      notify(`« ${file.name} » est joint à la page.`);
    } catch (error) {
      notify(error.message, "error");
    }
    ctx.setEditor(null);
    ctx.show(await api(pageUrl(workspace, "pages", ctx.page().id)));
  }

  // Ouvre le sélecteur de fichiers (dans le geste de l'utilisateur : sinon le navigateur le bloque).
  // replacing : le bloc en cours (« /pièce… ») est d'abord retiré.
  function pickFile(position, { replacing = false } = {}) {
    const input = el("input", { type: "file", hidden: true });
    document.body.append(input);
    const done = () => input.remove();
    input.addEventListener("cancel", () => (done(), ctx.setEditor(null), ctx.show(ctx.page())));
    input.addEventListener("change", async () => {
      const file = input.files[0];
      done();
      if (!file) return;
      let version = ctx.page().version;
      if (replacing) {
        const updated = await ctx.send({ action: "delete", position });
        if (!updated) return;
        version = updated.version;
      }
      await uploadFile(position, file, version);
    });
    input.click();
  }

  // « /pdf » : une page « source, Raw, Transcript » créée depuis l'adresse d'un PDF.
  function askPdfImport(position) {
    const url = el("input", { class: "page-create-input", type: "url", placeholder: "Adresse du PDF (https://…)", "aria-label": "Adresse du PDF" });
    const title = el("input", { class: "page-create-input", type: "text", placeholder: "Titre de la nouvelle page", "aria-label": "Titre de la nouvelle page" });
    const row = el("div", { class: "block-editing page-create pdf-import" }, [el("span", { "aria-hidden": "true" }, ["📑"]), url, title]);
    ctx.insertEditorAt(position, row);
    let done = false;
    ctx.setEditor({ dirty: () => !done && (url.value.trim() !== "" || title.value.trim() !== "") });
    const close = () => {
      done = true;
      ctx.setEditor(null);
      ctx.show(ctx.page());
    };
    const submit = async () => {
      done = true;
      notify("Téléchargement du PDF…");
      try {
        const child = await api(pageUrl(workspace, "imports", ctx.page().id), {
          method: "POST",
          body: { url: url.value.trim(), title: title.value.trim(), position, version: ctx.page().version },
        });
        ctx.setEditor(null);
        notify(`Page « ${child.title} » créée ; la transcription arrive dans un instant.`);
        location.hash = pageHref(workspace, child.id);
      } catch (error) {
        done = false;
        notify(error.message, "error");
      }
    };
    for (const input of [url, title]) {
      input.addEventListener("keydown", (event) => {
        if (event.key === "Escape") close();
        if (event.key !== "Enter") return;
        event.preventDefault();
        if (!url.value.trim()) return url.focus();
        if (!title.value.trim()) return title.focus();
        submit();
      });
    }
    row.addEventListener("focusout", () => setTimeout(() => !done && !row.contains(document.activeElement) && close(), 0));
    url.focus();
  }

  // Le titre de la nouvelle page (ou carte, ou tableau), demandé à l'endroit où elle se crée.
  function askPageTitle(position, kind = "page") {
    const { icon, label } = NEW_PAGE[kind];
    const input = el("input", { class: "page-create-input", type: "text", placeholder: label, "aria-label": label, ...NEW_PAGE[kind].input?.() });
    const row = el("div", { class: "block-editing page-create" }, [el("span", { "aria-hidden": "true" }, [icon]), input]);
    ctx.insertEditorAt(position, row);
    let done = false;
    ctx.setEditor({ dirty: () => !done && input.value.trim() !== "" });
    const close = () => {
      done = true;
      ctx.setEditor(null);
      ctx.show(ctx.page());
    };
    input.addEventListener("keydown", async (event) => {
      if (event.key === "Escape") close();
      if (event.key === "Enter" && input.value.trim()) {
        event.preventDefault();
        done = true;
        if (!(await createPage(position, input.value, kind))) close();
      }
    });
    input.addEventListener("blur", () => setTimeout(() => !done && close(), 0));
    input.focus();
  }

  return { createPage, pickFile, askPdfImport, askPageTitle };
}

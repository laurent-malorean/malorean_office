// Propriétés d'une page, comme dans Obsidian : un bloc « Propriétés » sous le titre, repliable.
// Une valeur se modifie au clic ; seules les propriétés texte se modifient ou se suppriment.

import { el } from "./dom.js";
import { notify } from "./notify.js";

const OPEN_KEY = "wiki.proprietes.ouvertes";
const URL = /^https?:\/\/\S+$/;

function rememberedOpen() {
  try {
    return localStorage.getItem(OPEN_KEY) !== "non";
  } catch {
    return true;
  }
}

function rememberOpen(open) {
  try {
    localStorage.setItem(OPEN_KEY, open ? "oui" : "non");
  } catch {
    /* préférence de confort : sans stockage, le bloc reste ouvert */
  }
}

// api : client de l'API ; onSaved : à appeler après un enregistrement (recharge la page).
export function renderProperties({ workspace, page, api, onSaved }) {
  const url = `/workspaces/${encodeURIComponent(workspace)}/properties/${page.id.split("/").map(encodeURIComponent).join("/")}`;

  async function save(name, value) {
    try {
      await api(url, { method: "PUT", body: { name, value, version: page.version } });
      onSaved();
      return true;
    } catch (error) {
      notify(error.message, "error");
      return false;
    }
  }

  function valueView(prop) {
    if (!prop.value) return [el("span", { class: "property-empty" }, ["Vide"])];
    if (URL.test(prop.value)) return [el("a", { href: prop.value, target: "_blank", rel: "noopener noreferrer" }, [prop.value])];
    return [prop.value];
  }

  function editValue(cell, prop) {
    const input = el("input", { class: "property-input", value: prop.value, "aria-label": `Valeur de ${prop.name}` });
    let done = false;
    const finish = async (keep) => {
      if (done) return;
      done = true;
      if (keep && input.value.trim() !== prop.value && (await save(prop.name, input.value))) return;
      cell.replaceChildren(...valueView(prop));
    };
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") finish(true);
      else if (event.key === "Escape") finish(false);
    });
    input.addEventListener("blur", () => finish(true));
    cell.replaceChildren(input);
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
  }

  function row(prop) {
    const value = el("div", { class: "property-value" }, valueView(prop));
    if (prop.editable) {
      value.addEventListener("click", (event) => {
        if (!event.target.closest("a, input")) editValue(value, prop);
      });
    } else {
      value.title = "Propriété qui n'est pas du texte : elle se modifie dans Obsidian.";
    }
    return el("div", { class: `property${prop.editable ? "" : " read-only"}`, "data-name": prop.name }, [
      el("div", { class: "property-key", title: prop.name }, [prop.name]),
      value,
      prop.editable
        ? el("button", { type: "button", class: "property-remove", title: "Supprimer la propriété", "aria-label": `Supprimer ${prop.name}`, onclick: () => save(prop.name, null) }, ["×"])
        : el("span", { class: "property-remove" }),
    ]);
  }

  const list = el("div", { class: "property-list" }, page.properties.map(row));
  const add = el("button", { type: "button", class: "property-add" }, ["+ Ajouter une propriété"]);
  add.addEventListener("click", () => {
    const name = el("input", { class: "property-input", placeholder: "nom", "aria-label": "Nom de la propriété" });
    const value = el("input", { class: "property-input", placeholder: "valeur", "aria-label": "Valeur de la propriété" });
    const adding = el("div", { class: "property adding" }, [name, value, el("span", { class: "property-remove" })]);
    const cancel = () => (adding.remove(), (add.hidden = false));
    const confirm = async () => {
      const key = name.value.trim();
      if (!key) return name.focus();
      if (page.properties.some((p) => p.name === key)) return notify(`La propriété « ${key} » existe déjà.`, "error");
      await save(key, value.value);
    };
    for (const input of [name, value]) {
      input.addEventListener("keydown", (event) => {
        if (event.key === "Enter") (input === name ? value.focus() : confirm());
        else if (event.key === "Escape") cancel();
      });
    }
    add.hidden = true;
    list.append(adding);
    section.classList.remove("collapsed");
    name.focus();
  });

  const toggle = el("button", { type: "button", class: "properties-toggle", "aria-expanded": "true" }, ["Propriétés"]);
  const section = el("section", { class: `properties${page.properties.length ? "" : " empty"}` }, [toggle, list, add]);
  const setOpen = (open) => {
    section.classList.toggle("collapsed", !open);
    toggle.setAttribute("aria-expanded", String(open));
  };
  // Sans propriété, rien à replier : le bouton d'ajout reste visible.
  setOpen(rememberedOpen() || !page.properties.length);
  toggle.addEventListener("click", () => {
    const open = section.classList.contains("collapsed");
    setOpen(open);
    rememberOpen(open);
  });
  return section;
}

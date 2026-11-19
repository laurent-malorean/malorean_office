// Éditeur de blocs : la poignée qui apparaît au survol d'un bloc. « + » ajoute un bloc en dessous ; « ⋮⋮ » ouvre le
// menu du bloc (modifier, insérer, nouvelle page, monter, descendre, supprimer) ou se glisse pour le déplacer.
//
// act : { busy() (une saisie est ouverte), add(position), edit(position), insertAbove(position),
// newPageBelow(position), move(position, offset), remove(position), last() (position du dernier bloc) }.

import { el } from "./dom.js";
import { dropOffset } from "./block-model.js";

let openMenu = null;

// Un seul écouteur pour toute la page : un clic ailleurs ferme le menu du bloc.
document.addEventListener("click", (event) => {
  if (openMenu && !openMenu.contains(event.target)) openMenu.hidden = true;
});

export function attachBlockHandle(container, blockElement, act) {
  const handle = el("div", { class: "block-handle", hidden: true }, [
    el("button", { type: "button", class: "handle-button", title: "Ajouter un bloc ou une page en dessous", "aria-label": "Ajouter un bloc ou une page en dessous" }, ["+"]),
    el("button", { type: "button", class: "handle-button drag", draggable: "true", title: "Glisser pour déplacer, cliquer pour les actions", "aria-label": "Actions du bloc" }, ["⋮⋮"]),
  ]);
  const [addButton, menuButton] = handle.children;
  const menu = el("div", { class: "block-menu", role: "menu", hidden: true });
  container.append(handle, menu);
  let hovered = null;

  const topLevelBlocks = () =>
    [...container.querySelectorAll(":scope > [data-block], :scope > .block-list > [data-block]")].sort(
      (a, b) => a.dataset.block - b.dataset.block,
    );

  let hideTimer = null;
  container.addEventListener("mousemove", (event) => {
    clearTimeout(hideTimer);
    // Bouton enfoncé : début d'un glisser, le bloc visé ne doit plus changer.
    if (act.busy() || !menu.hidden || event.buttons || event.target.closest(".block-handle")) return;
    // Dans la marge, on prend le bloc qui se trouve à la même hauteur.
    const block =
      event.target.closest("[data-block]") ??
      topLevelBlocks().find((b) => {
        const box = b.getBoundingClientRect();
        return event.clientY >= box.top && event.clientY <= box.bottom;
      });
    if (!block || !container.contains(block)) return;
    hovered = Number(block.dataset.block);
    const box = block.getBoundingClientRect();
    const origin = container.getBoundingClientRect();
    handle.style.top = `${box.top - origin.top}px`;
    handle.hidden = false;
  });
  // Un court délai laisse le temps d'atteindre la poignée.
  container.addEventListener("mouseleave", () => {
    hideTimer = setTimeout(() => menu.hidden && (handle.hidden = true), 400);
  });

  addButton.addEventListener("click", () => {
    handle.hidden = true;
    act.add(hovered + 1); // comme dans Notion : « + » ouvre le menu des blocs et pages à insérer
  });

  menuButton.addEventListener("click", (event) => {
    event.stopPropagation();
    const position = hovered;
    const item = (label, action, disabled = false) =>
      el("button", { type: "button", role: "menuitem", class: "block-menu-item", disabled, onclick: () => ((menu.hidden = true), (handle.hidden = true), action()) }, [label]);
    menu.replaceChildren(
      item("Modifier", () => act.edit(position)),
      item("Insérer au-dessus", () => act.insertAbove(position)),
      item("Nouvelle page en dessous", () => act.newPageBelow(position)),
      item("Monter", () => act.move(position, -1), position === 0),
      item("Descendre", () => act.move(position, 1), position === act.last()),
      el("div", { class: "block-menu-sep" }),
      item("Supprimer", () => act.remove(position)),
    );
    menu.style.top = handle.style.top;
    menu.hidden = false;
    openMenu = menu;
  });

  // --- Glisser-déposer avec la poignée ⋮⋮ ---

  const dropLine = el("div", { class: "drop-line", hidden: true });
  container.append(dropLine);
  let dragged = null;
  let dropAt = null; // position d'insertion : avant le bloc dropAt (ou à la fin)

  let pressed = null;
  menuButton.addEventListener("mousedown", () => (pressed = hovered));

  menuButton.addEventListener("dragstart", (event) => {
    dragged = pressed ?? hovered;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(dragged));
    const block = blockElement(dragged);
    if (block) event.dataTransfer.setDragImage(block, 0, 0);
    requestAnimationFrame(() => block?.classList.add("dragging"));
  });

  container.addEventListener("dragover", (event) => {
    if (dragged === null) return;
    event.preventDefault();
    const blocks = topLevelBlocks();
    const index = blocks.findIndex((b) => {
      const box = b.getBoundingClientRect();
      return event.clientY < box.top + box.height / 2;
    });
    dropAt = index === -1 ? blocks.length : index;
    const origin = container.getBoundingClientRect();
    const reference = blocks[Math.min(dropAt, blocks.length - 1)].getBoundingClientRect();
    const y = dropAt < blocks.length ? reference.top : reference.bottom;
    dropLine.style.top = `${y - origin.top - 1}px`;
    dropLine.hidden = false;
  });

  container.addEventListener("drop", (event) => {
    if (dragged === null || dropAt === null) return;
    event.preventDefault();
    const offset = dropOffset(dragged, dropAt);
    const position = dragged;
    endDrag();
    if (offset !== 0) act.move(position, offset);
  });

  const endDrag = () => {
    blockElement(dragged ?? -1)?.classList.remove("dragging");
    dragged = null;
    dropAt = null;
    dropLine.hidden = true;
    handle.hidden = true;
  };
  menuButton.addEventListener("dragend", endDrag);
}

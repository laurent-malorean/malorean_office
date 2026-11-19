// Pièces jointes déposées : fichiers envoyés l'un après l'autre, glissés depuis l'ordinateur (entre deux blocs, ou
// ailleurs sur la page : à la fin) ou collés.

import { pageUrl } from "./api-client.js";
import { notify } from "./notify.js";

// La ligne qui montre où ira ce qu'on glisse : avant le bloc sous le pointeur (dans sa moitié haute), ou à la fin.
// Rend la position d'insertion parmi les blocs de premier niveau.
export function showDropLine(container, line, blocks, clientY) {
  const index = blocks.findIndex((b) => {
    const box = b.getBoundingClientRect();
    return clientY < box.top + box.height / 2;
  });
  const dropAt = index === -1 ? blocks.length : index;
  const origin = container.getBoundingClientRect();
  const reference = blocks[Math.min(dropAt, blocks.length - 1)].getBoundingClientRect();
  const y = dropAt < blocks.length ? reference.top : reference.bottom;
  line.style.top = `${y - origin.top - 1}px`;
  line.hidden = false;
  return dropAt;
}

const carriesFiles = (event) => [...(event.dataTransfer?.types ?? [])].includes("Files");

// Des fichiers glissés sur les blocs : lâchés là où la ligne les montre.
export function attachFileDrops(container, line, blocks, dropFiles) {
  let dropAt = null;
  const end = () => ((dropAt = null), (line.hidden = true));
  container.addEventListener("dragover", (event) => {
    if (!carriesFiles(event) || !blocks().length) return;
    event.preventDefault();
    dropAt = showDropLine(container, line, blocks(), event.clientY);
  });
  container.addEventListener("dragleave", (event) => carriesFiles(event) && !container.contains(event.relatedTarget) && end());
  container.addEventListener("drop", (event) => {
    if (!carriesFiles(event)) return;
    event.preventDefault();
    const position = dropAt ?? blocks().length;
    end();
    dropFiles(position, [...event.dataTransfer.files]);
  });
}

// Les fichiers d'un « coller » (une capture d'écran…), ou null : le texte collé suit son cours.
export function pastedFiles(event) {
  const files = [...(event.clipboardData?.files ?? [])];
  if (!files.length) return null;
  event.preventDefault();
  return files;
}

// Fichiers lâchés hors des blocs, ou collés hors d'une saisie : attachAtEnd(fichiers). Sans cela, le navigateur
// ouvrirait le fichier lâché à la place du wiki.
export function listenOutsideBlocks(attachAtEnd) {
  document.addEventListener("dragover", (event) => carriesFiles(event) && event.preventDefault());
  document.addEventListener("drop", (event) => {
    if (!carriesFiles(event) || event.defaultPrevented) return;
    event.preventDefault();
    attachAtEnd([...event.dataTransfer.files]);
  });
  document.addEventListener("paste", (event) => {
    if (event.defaultPrevented || event.target.closest?.("input, textarea, [contenteditable]")) return;
    const files = pastedFiles(event);
    if (files) attachAtEnd(files);
  });
}

// Envoi des fichiers d'une page. ctx : { api, workspace, page() (la page affichée), setEditor(null), show(page) }.
export function fileUploads(ctx) {
  const { api, workspace } = ctx;

  // Le fichier est envoyé, et son bloc apparaît à cet endroit. Rend s'il est joint, et la page redessinée.
  async function uploadFile(position, file, version = ctx.page().version) {
    const query = new URLSearchParams({ name: file.name, position, version });
    notify(`Envoi de « ${file.name} »…`);
    let ok = false;
    try {
      await api(`${pageUrl(workspace, "attachments", ctx.page().id)}?${query}`, { method: "POST", file });
      notify(`« ${file.name} » est joint à la page.`);
      ok = true;
    } catch (error) {
      notify(error.message, "error");
    }
    ctx.setEditor(null);
    const shown = await api(pageUrl(workspace, "pages", ctx.page().id));
    ctx.show(shown);
    return { ok, page: shown };
  }

  // Chacun devient une pièce jointe, à la suite, à partir de cette position.
  async function uploadFiles(position, files) {
    let version = ctx.page().version;
    for (const file of files) {
      const { ok, page } = await uploadFile(position, file, version);
      if (ok) position += 1;
      version = page.version;
    }
  }

  return { uploadFile, uploadFiles };
}

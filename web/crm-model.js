// CRM : les règles de l'écran, sans écran (testées sans navigateur). Le serveur donne les actions dans l'ordre
// d'affichage (en cours d'abord, puis terminées, chaque groupe du plus récent au plus ancien).

export const OPEN_STATUSES = ["TODO", "Progress", "WaitingFor"];

export const isOpen = (status) => OPEN_STATUSES.includes(status);

// La date du jour (celle de l'appareil), au format 2026-10-26.
export function today(now = new Date()) {
  const two = (n) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

// Une action IN naît en TODO ; une action OUT au statut choisi, Done par défaut (un appel déjà passé).
export const initialStatus = (direction, chosen) => (direction === "IN" ? "TODO" : chosen || "Done");

export const actionLine = (a) => `${a.date} · ${a.direction} · ${a.status} · ${a.title}`;

// Les actions en cours et les terminées, dans l'ordre du serveur.
export const splitActions = (actions) => ({ open: actions.filter((a) => isOpen(a.status)), closed: actions.filter((a) => !isOpen(a.status)) });

// En retard : en cours, et à faire avant aujourd'hui.
export const isLate = (action, day) => isOpen(action.status) && action.date < day;

const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

// Les personnes dont le nom contient la recherche, sans compter majuscules ni accents.
export function filterPeople(people, query) {
  const wanted = plain(query);
  return wanted ? people.filter((p) => plain(p.title).includes(wanted)) : people;
}

// Le Kanban des actions : une colonne par statut, dans l'ordre des statuts ; dans chaque colonne, de la plus ancienne
// à la plus récente. Done et Cancel ne gardent que les 30 derniers jours (les autres restent sur la fiche).
export const STATUSES = ["TODO", "Progress", "WaitingFor", "Done", "Cancel"];
const KEPT_DAYS = 30;

export function boardColumns(actions, day) {
  const since = daysBefore(day, KEPT_DAYS);
  const shown = actions.filter((a) => isOpen(a.status) || a.date >= since);
  const byDate = [...shown].sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
  return STATUSES.map((status) => ({ status, cards: byDate.filter((a) => a.status === status) }));
}

function daysBefore(day, days) {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() - days);
  return date.toISOString().slice(0, 10);
}

// Les actions d'une personne (celles du CRM qui la nomment), dans l'ordre du serveur.
export const actionsOf = (actions, personId) => actions.filter((a) => a.person?.id === personId);

export const openCount = (actions) => actions.filter((a) => isOpen(a.status)).length;

export const openLabel = (count) => (count === 0 ? "Aucune action en cours" : `${count} action${count > 1 ? "s" : ""} en cours`);

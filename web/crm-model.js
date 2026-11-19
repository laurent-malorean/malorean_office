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

// Le retard d'une action en cours : de combien de jours sa date est passée (0 le jour même, et pour une action terminée
// ou annulée, qui n'est jamais en retard). Des jours calendaires : le changement d'heure ne les décale pas.
const DAY_MS = 86_400_000;
const dayNumber = (day) => Math.floor(Date.UTC(Number(day.slice(0, 4)), Number(day.slice(5, 7)) - 1, Number(day.slice(8, 10))) / DAY_MS);
export const lateDays = (action, day) => (isOpen(action.status) && action.date < day ? dayNumber(day) - dayNumber(action.date) : 0);

// En retard : en cours, et à faire avant aujourd'hui (à partir du jour qui suit sa date).
export const isLate = (action, day) => lateDays(action, day) > 0;

// À faire aujourd'hui : en cours, et datée du jour ; demain elle sera en retard.
export const isDueToday = (action, day) => isOpen(action.status) && action.date === day;

export const lateLabel = (days) => `En retard de ${days} jour${days > 1 ? "s" : ""}`;

// Les actions en cours, la plus en retard (la plus ancienne) d'abord : l'ordre d'une personne dans l'arbre des entreprises.
export const openByUrgency = (actions) => actions.filter((a) => isOpen(a.status)).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));

// Combien d'actions d'un groupe sont en retard, combien sont à faire aujourd'hui.
export const urgencyOf = (actions, day) => ({ late: lateCount(actions, day), today: actions.filter((a) => isDueToday(a, day)).length });

export const lateCount = (actions, day) => actions.filter((a) => isLate(a, day)).length;

const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

// Les personnes dont le nom contient la recherche, sans compter majuscules ni accents.
export function filterPeople(people, query) {
  const wanted = plain(query);
  return wanted ? people.filter((p) => plain(p.title).includes(wanted)) : people;
}

// Idem pour les entreprises.
export const filterCompanies = filterPeople;

// Le Kanban des actions : une colonne par statut, dans l'ordre des statuts. Une colonne en cours va de la plus ancienne
// à la plus récente ; Done et Cancel ne montrent que leurs 10 plus récentes, la plus récente d'abord (le reste : la page
// du statut). `total` : le nombre d'actions du statut, montrées ou non.
export const STATUSES = ["TODO", "Progress", "WaitingFor", "Done", "Cancel"];
export const FIRST_OPEN_STATUS = STATUSES[0]; // où naît une action ajoutée depuis un jour de « Ma semaine »
const CLOSED_SHOWN = 10;
const byDate = (a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0);

export const allOfStatus = (actions, status) => actions.filter((a) => a.status === status).sort((a, b) => byDate(b, a));

export function boardColumns(actions) {
  return STATUSES.map((status) => {
    const total = actions.filter((a) => a.status === status).length;
    const cards = isOpen(status) ? actions.filter((a) => a.status === status).sort(byDate) : allOfStatus(actions, status).slice(0, CLOSED_SHOWN);
    return { status, cards, total };
  });
}

// Une ligne de l'historique d'une action.
export function changeLabel({ field, before, after }) {
  if (field === "created") return `Créée (${after})`;
  return `${field === "status" ? "Statut" : "Date"} : ${before} → ${after}`;
}

// Ma semaine : une colonne « En retard » (les actions en cours d'avant le lundi affiché, la plus ancienne d'abord), puis les
// sept jours du lundi au dimanche, chacun avec ses actions en cours. Des jours calendaires : le changement d'heure ne les décale pas.
export function addDays(day, count) {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + count);
  return date.toISOString().slice(0, 10);
}

export const weekStart = (day) => addDays(day, -((new Date(`${day}T12:00:00Z`).getUTCDay() + 6) % 7));

export function weekColumns(actions, monday) {
  const open = actions.filter((a) => isOpen(a.status));
  const days = Array.from({ length: 7 }, (_, i) => addDays(monday, i));
  return [
    { key: "late", cards: open.filter((a) => a.date < monday).sort(byDate) },
    ...days.map((day) => ({ key: day, cards: open.filter((a) => a.date === day) })),
  ];
}

// Les actions d'une personne (celles du CRM qui la nomment), dans l'ordre du serveur.
export const actionsOf = (actions, personId) => actions.filter((a) => a.person?.id === personId);

export const openCount = (actions) => actions.filter((a) => isOpen(a.status)).length;

// La bannière du CRM : deux pastilles, les actions à faire (TODO) et les actions en cours (Progress), chacune suivie de
// « · M en retard » s'il y en a. Une action en attente (WaitingFor) n'est dans aucune des deux.
const BANNER_CHIPS = [["todo", "TODO", "à faire"], ["progress", "Progress", "en cours"]];

export function countChips(actions, day) {
  return BANNER_CHIPS.map(([kind, status, label]) => {
    const mine = actions.filter((a) => a.status === status);
    const late = lateCount(mine, day);
    return { kind, text: `${mine.length} action${mine.length > 1 ? "s" : ""} ${label}${late > 0 ? ` · ${late} en retard` : ""}`, empty: mine.length === 0 };
  });
}

// --- Le filtre du Kanban par projets : des projets cochés, cumulables ; aucun coché : tous ---

// Les actions montrées : celles des projets cochés (une action sans projet n'est montrée que quand aucun n'est coché).
export const visibleActions = (actions, selected) => (selected.size === 0 ? actions : actions.filter((a) => selected.has(a.project_id)));

// La recherche d'actions : un mot du titre ou de la description (sans compter majuscules ni accents), une personne (sa page),
// une entreprise (son titre, NODATA comprise) ; ce qui est donné s'additionne, ce qui ne l'est pas ne filtre pas.
export function searchActions(actions, { query = "", person = "", company = "" }) {
  const wanted = plain(query);
  return actions.filter((a) =>
    (!wanted || plain(`${a.title} ${a.description ?? ""}`).includes(wanted)) &&
    (!person || a.person?.id === person) &&
    (!company || a.company === company));
}

// Les projets cochés après un clic sur un projet : coché s'il ne l'était pas, décoché sinon. L'ensemble d'origine ne change pas.
export function toggleProject(selected, projectId) {
  const next = new Set(selected);
  if (!next.delete(projectId)) next.add(projectId);
  return next;
}

// Un projet supprimé n'est plus coché.
export const keptProjects = (selected, projects) => new Set([...selected].filter((id) => projects.some((p) => p.id === id)));

// Le projet d'une nouvelle action créée depuis le Kanban : celui du filtre, s'il n'y en a qu'un ; sinon, aucun.
export const projectForNewAction = (selected) => (selected.size === 1 ? [...selected][0] : null);

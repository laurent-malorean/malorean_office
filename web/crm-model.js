// CRM : les règles de l'écran, sans écran (testées sans navigateur). Le serveur donne les actions dans l'ordre
// d'affichage (en cours d'abord, puis terminées, chaque groupe du plus récent au plus ancien).

import { daysPast } from "./due.js";
import { tagsOf } from "./kanban-board.js";
import { toggled } from "./selection.js";
import { plain } from "./text-search.js";

// Seules Done et Cancel terminent une action ; TODO et les étapes du CRM sont « en cours ».
export const CLOSED_STATUSES = ["Done", "Cancel"];

export const isOpen = (status) => !CLOSED_STATUSES.includes(status);

// Une action IN naît en TODO ; une action OUT au statut choisi, Done par défaut (un appel déjà passé) ; une action sans
// sens au statut choisi, TODO par défaut.
export const initialStatus = (direction, chosen) => (direction === "IN" ? "TODO" : chosen || (direction === "OUT" ? "Done" : "TODO"));

// Le libellé d'un sens, sa flèche dans le sens de l'échange.
export const directionLabel = (direction) => (direction === "IN" ? "← IN" : "OUT →");

const NODATA = "NODATA";

// Les entreprises d'une action : celles de ses personnes (leur entreprise du moment), chacune une fois ; NODATA sans personne.
export const companiesOf = (a) => (a.persons.length ? [...new Set(a.persons.map((p) => p.company || NODATA))] : [NODATA]);

// Le début d'une ligne d'action, avant son projet et son titre : date · sens · statut, puis ses personnes et leurs entreprises
// si l'écran ne les dit pas déjà (withPerson) ; une action sans personne n'en dit rien.
export function actionLead(a, { withPerson = false } = {}) {
  const persons = withPerson && a.persons.length ? [a.persons.map((p) => p.title).join(", "), companiesOf(a).join(", ")] : [];
  return [a.date, a.direction, a.status, ...persons].filter(Boolean).join(" · ");
}

// Les personnes d'une carte, une par ligne « Nom (entreprise) » : les deux premières, puis « +N » pour les autres.
const SHOWN_PERSONS = 2;
export function personsLine(a) {
  const shown = a.persons.slice(0, SHOWN_PERSONS).map((p) => `${p.title} (${p.company || NODATA})`);
  return a.persons.length > SHOWN_PERSONS ? [...shown, `+${a.persons.length - SHOWN_PERSONS}`] : shown;
}

// Les actions d'un groupe, chacune une fois (une action à plusieurs personnes d'une même entreprise ne compte qu'une fois).
export const uniqueActions = (actions) => [...new Map(actions.map((a) => [a.id, a])).values()];

// Une personne dans une liste à choisir : son nom et son entreprise (NODATA si elle n'en a pas).
export const personLabel = (p) => `${p.title} · ${p.company || "NODATA"}`;

// Les actions en cours et les terminées, dans l'ordre du serveur.
export const splitActions = (actions) => ({ open: actions.filter((a) => isOpen(a.status)), closed: actions.filter((a) => !isOpen(a.status)) });

// Le retard d'une action en cours : de combien de jours sa date est passée (0 le jour même, et pour une action terminée
// ou annulée, qui n'est jamais en retard).
export const lateDays = (action, day) => (isOpen(action.status) ? daysPast(action.date, day) : 0);

// En retard : en cours, et à faire avant aujourd'hui (à partir du jour qui suit sa date).
export const isLate = (action, day) => lateDays(action, day) > 0;

// À faire aujourd'hui : en cours, et datée du jour ; demain elle sera en retard.
export const isDueToday = (action, day) => isOpen(action.status) && action.date === day;

// Les actions en cours, la plus en retard (la plus ancienne) d'abord : l'ordre d'une personne dans l'arbre des entreprises.
export const openByUrgency = (actions) => actions.filter((a) => isOpen(a.status)).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));

// Combien d'actions d'un groupe sont en retard, combien sont à faire aujourd'hui.
export const urgencyOf = (actions, day) => ({ late: lateCount(actions, day), today: actions.filter((a) => isDueToday(a, day)).length });

export const lateCount = (actions, day) => actions.filter((a) => isLate(a, day)).length;

const wanted = (query) => plain(query).trim();

// Les personnes dont le nom contient la recherche, sans compter majuscules ni accents.
export function filterPeople(people, query) {
  const text = wanted(query);
  return text ? people.filter((p) => plain(p.title).includes(text)) : people;
}

// Idem pour les entreprises.
export const filterCompanies = filterPeople;

// Le Kanban des actions : une colonne par statut, dans l'ordre des statuts. Une colonne en cours va de la plus ancienne
// à la plus récente ; Done et Cancel ne montrent que leurs 10 plus récentes, la plus récente d'abord (le reste : la page
// du statut). `total` : le nombre d'actions du statut, montrées ou non.
export const FIRST_OPEN_STATUS = "TODO"; // où naît une action ajoutée depuis un jour de « Ma semaine »
const CLOSED_SHOWN = 10;
const byDate = (a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0);

export const allOfStatus = (actions, status) => actions.filter((a) => a.status === status).sort((a, b) => byDate(b, a));

// Une colonne en cours : les actions classées à la main d'abord (par rang), puis les autres par date. Une colonne terminée
// n'a pas d'ordre à la main : la plus récente d'abord.
const byRankThenDate = (a, b) => (a.rank ?? Infinity) - (b.rank ?? Infinity) || byDate(a, b);

// Les ids d'une colonne après avoir lâché une carte à `place`, parmi les autres cartes (la sienne est retirée, puis remise).
export function orderedWith(ids, movedId, place) {
  const others = ids.filter((id) => id !== movedId);
  others.splice(Math.min(place, others.length), 0, movedId);
  return others;
}

// Les colonnes du Kanban : une par statut du CRM (statuses : ceux que le serveur donne, dans l'ordre). Une action dont le statut
// n'est plus une colonne du CRM (page écrite à la main) est rangée dans la première : elle ne disparaît pas.
export function boardColumns(actions, statuses) {
  const columnOf = (a) => (statuses.includes(a.status) ? a.status : statuses[0]);
  return statuses.map((status) => {
    const mine = actions.filter((a) => columnOf(a) === status);
    const cards = isOpen(status) ? mine.sort(byRankThenDate) : mine.sort((a, b) => byDate(b, a)).slice(0, CLOSED_SHOWN);
    return { status, cards, total: mine.length };
  });
}

// --- Les étapes d'un CRM : les colonnes d'entre TODO et Done, à lui ---

// Les étapes : les statuts d'entre TODO (le premier) et Done, Cancel (les deux derniers).
export const stepsOf = (statuses) => statuses.slice(1, -2);

// Ce qu'on envoie au serveur : les étapes voulues, dans l'ordre, chacune avec le nom qu'elle portait (was) ; une neuve n'en a pas.
const keep = (names) => names.map((name) => ({ name, was: name }));
export const addStep = (statuses, name) => [...keep(stepsOf(statuses)), { name }];
export const renameStep = (statuses, from, name) => keep(stepsOf(statuses)).map((step) => (step.name === from ? { name, was: from } : step));
export const removeStep = (statuses, name) => keep(stepsOf(statuses).filter((step) => step !== name));

// Déplace l'étape `from` (sa place parmi les étapes) avant l'étape `to`, comme une colonne de Kanban ; null si rien ne change.
export function moveStep(statuses, from, to) {
  const names = [...stepsOf(statuses)];
  const target = to > from ? to - 1 : to;
  if (target === from) return null;
  const [name] = names.splice(from, 1);
  names.splice(target, 0, name);
  return keep(names);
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

// Les actions d'une personne (celles du CRM qui la nomment parmi leurs personnes), dans l'ordre du serveur.
export const actionsOf = (actions, personId) => actions.filter((a) => a.persons.some((p) => p.id === personId));

export const openCount = (actions) => actions.filter((a) => isOpen(a.status)).length;

// La bannière du CRM : deux pastilles, les actions à faire (TODO, avec celles dont le statut a disparu : elles sont dans sa colonne) et
// les actions en cours (toutes les étapes d'entre TODO et Done), chacune suivie de « · M en retard » s'il y en a.
export function countChips(actions, day, statuses) {
  const steps = stepsOf(statuses);
  const chips = [["todo", "à faire", (a) => a.status === "TODO" || !statuses.includes(a.status)], ["progress", "en cours", (a) => steps.includes(a.status)]];
  return chips.map(([kind, label, wanted]) => {
    const mine = actions.filter(wanted);
    const late = lateCount(mine, day);
    return { kind, text: `${mine.length} action${mine.length > 1 ? "s" : ""} ${label}${late > 0 ? ` · ${late} en retard` : ""}`, empty: mine.length === 0 };
  });
}

// --- Le filtre du Kanban par projets : des projets cochés, cumulables ; aucun coché : tous ---

// Les actions montrées : celles des projets cochés (une action sans projet n'est montrée que quand aucun n'est coché).
export const visibleActions = (actions, selected) => (selected.size === 0 ? actions : actions.filter((a) => selected.has(a.project_id)));

// La recherche d'actions : un mot du titre ou de la description (sans compter majuscules ni accents), une personne (sa page),
// une entreprise (son titre, NODATA comprise), des tags cochés (au moins un) ; une action reste si au moins une de ses
// personnes (ou de ses entreprises) correspond ; ce qui est donné s'additionne, ce qui ne l'est pas ne filtre pas.
export function searchActions(actions, { query = "", person = "", company = "", tags = new Set() }) {
  const text = wanted(query);
  const ticked = new Set([...tags].map(plain));
  return actions.filter((a) =>
    (!text || plain(`${a.title} ${a.description ?? ""}`).includes(text)) &&
    (!person || a.persons.some((p) => p.id === person)) &&
    (!company || companiesOf(a).includes(company)) &&
    (ticked.size === 0 || (a.tags ?? []).some((tag) => ticked.has(plain(tag)))));
}

// Les tags du CRM : ceux de ses actions, chacun une fois, par ordre alphabétique.
export const actionTags = tagsOf;

// Les projets cochés après un clic sur un projet : coché s'il ne l'était pas, décoché sinon. L'ensemble d'origine ne change pas.
export const toggleProject = toggled;

// Un projet supprimé n'est plus coché.
export const keptProjects = (selected, projects) => new Set([...selected].filter((id) => projects.some((p) => p.id === id)));

// Le projet d'une nouvelle action créée depuis le Kanban : celui du filtre, s'il n'y en a qu'un ; sinon, aucun.
export const projectForNewAction = (selected) => (selected.size === 1 ? [...selected][0] : null);

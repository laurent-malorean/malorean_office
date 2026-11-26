import { readFileSync } from "node:fs";
// CRM : les règles de l'écran, sans navigateur (date du jour, statut de départ, actions en cours et terminées, retard,
// recherche d'une personne, colonnes du Kanban des actions).
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  actionLead, personLabel, actionsOf, uniqueActions, personsLine, companiesOf, addDays, allOfStatus, boardColumns, weekColumns, weekStart, searchActions, changeLabel, filterCompanies, openByUrgency, urgencyOf, filterPeople, initialStatus, isDueToday, isLate, lateCount, lateDays, openCount, countChips, orderedWith, stepsOf, addStep, renameStep, removeStep, moveStep,
  keptProjects, projectForNewAction, splitActions, toggleProject, visibleActions, actionTags,
} from "../../web/crm-model.js";

test("une action IN naît en TODO ; une action OUT au statut choisi, Done par défaut", () => {
  assert.equal(initialStatus("IN", "Done"), "TODO");
  assert.equal(initialStatus("OUT"), "Done");
  assert.equal(initialStatus("OUT", "WaitingFor"), "WaitingFor");
});

test("une action sans sens naît au statut choisi, TODO par défaut", () => {
  assert.equal(initialStatus("", "Progress"), "Progress");
  assert.equal(initialStatus(""), "TODO");
});

test("le début d'une ligne d'action : date · sens · statut, puis ses personnes et leurs entreprises si on les demande", () => {
  const marie = { id: "p/marie", title: "Marie Durand", company: "Acme" };
  const paul = { id: "p/paul", title: "Paul Martin", company: "NODATA" };
  const a = { date: "2026-11-03", direction: "IN", status: "WaitingFor", title: "Interview", persons: [marie] };
  assert.equal(actionLead(a), "2026-11-03 · IN · WaitingFor");
  assert.equal(actionLead(a, { withPerson: true }), "2026-11-03 · IN · WaitingFor · Marie Durand · Acme");
  assert.equal(actionLead({ ...a, persons: [marie, paul] }, { withPerson: true }), "2026-11-03 · IN · WaitingFor · Marie Durand, Paul Martin · Acme, NODATA");
  assert.equal(actionLead({ ...a, persons: [marie, { ...paul, id: "p/zoe", title: "Zoé" , company: "Acme" }] }, { withPerson: true }), "2026-11-03 · IN · WaitingFor · Marie Durand, Zoé · Acme");
});

test("une action sans personne ne dit ni personne ni entreprise", () => {
  assert.equal(actionLead({ date: "2026-11-18", direction: "", status: "Progress", persons: [] }, { withPerson: true }), "2026-11-18 · Progress");
});

test("les entreprises d'une action : celles de ses personnes, chacune une fois ; NODATA sans personne", () => {
  assert.deepEqual(companiesOf({ persons: [{ company: "Acme" }, { company: "Acme" }, { company: "NODATA" }] }), ["Acme", "NODATA"]);
  assert.deepEqual(companiesOf({ persons: [] }), ["NODATA"]);
});

test("les personnes d'une carte : « Nom (entreprise) », une par ligne, les deux premières puis « +N »", () => {
  const p = (n) => ({ title: `P${n}`, company: "Acme" });
  assert.deepEqual(personsLine({ persons: [] }), []);
  assert.deepEqual(personsLine({ persons: [p(1)] }), ["P1 (Acme)"]);
  assert.deepEqual(personsLine({ persons: [p(1), p(2), p(3), p(4)] }), ["P1 (Acme)", "P2 (Acme)", "+2"]);
});

test("une action à plusieurs personnes d'un même groupe ne compte qu'une fois", () => {
  const a = { id: "a1" };
  assert.deepEqual(uniqueActions([a, { id: "a2" }, a]).map((x) => x.id), ["a1", "a2"]);
});

test("une personne à choisir se lit avec son entreprise, NODATA comprise", () => {
  assert.equal(personLabel({ title: "Marie Durand", company: "Acme" }), "Marie Durand · Acme");
  assert.equal(personLabel({ title: "Paul Martin", company: "NODATA" }), "Paul Martin · NODATA");
  assert.equal(personLabel({ title: "Léa Roux" }), "Léa Roux · NODATA");
});

test("les actions en cours d'un côté, les terminées de l'autre", () => {
  const actions = [{ status: "TODO" }, { status: "WaitingFor" }, { status: "Done" }, { status: "Cancel" }];
  const { open, closed } = splitActions(actions);
  assert.deepEqual(open.map((a) => a.status), ["TODO", "WaitingFor"]);
  assert.deepEqual(closed.map((a) => a.status), ["Done", "Cancel"]);
});

test("une action en cours dont la date est passée est en retard ; une terminée, jamais", () => {
  assert.equal(isLate({ status: "TODO", date: "2026-10-25" }, "2026-10-26"), true);
  assert.equal(isLate({ status: "Progress", date: "2026-10-26" }, "2026-10-26"), false);
  assert.equal(isLate({ status: "Done", date: "2026-10-01" }, "2026-10-26"), false);
});

test("une personne se trouve par son nom, sans compter majuscules ni accents", () => {
  const people = [{ title: "Jean Dupont" }, { title: "Hélène Martin" }];
  assert.deepEqual(filterPeople(people, "helene").map((p) => p.title), ["Hélène Martin"]);
  assert.deepEqual(filterPeople(people, "  ").map((p) => p.title), ["Jean Dupont", "Hélène Martin"]);
  assert.deepEqual(filterPeople(people, "DUP").map((p) => p.title), ["Jean Dupont"]);
});

test("le Kanban des actions : une colonne par statut, chacune de la plus ancienne à la plus récente", () => {
  const actions = [
    { title: "b", status: "TODO", date: "2026-10-20" },
    { title: "a", status: "TODO", date: "2026-10-02" },
    { title: "c", status: "WaitingFor", date: "2026-10-25" },
  ];
  const columns = boardColumns(actions, STATUSES);
  assert.deepEqual(columns.map((c) => [c.status, c.cards.map((a) => a.title)]), [
    ["TODO", ["a", "b"]], ["Progress", []], ["WaitingFor", ["c"]], ["Done", []], ["Cancel", []],
  ]);
});

test("Done et Cancel ne montrent que les 10 plus récentes, la plus récente d'abord, avec leur total ; une action en cours, toujours", () => {
  const closed = Array.from({ length: 12 }, (_, i) => ({ title: `d${i}`, status: "Done", date: `2026-10-${String(i + 1).padStart(2, "0")}` }));
  const actions = [...closed, { title: "annulée", status: "Cancel", date: "2020-01-01" }, { title: "oubliée", status: "TODO", date: "2025-01-01" }];
  const columns = Object.fromEntries(boardColumns(actions, STATUSES).map((c) => [c.status, c]));
  assert.deepEqual(columns.Done.cards.map((a) => a.title), ["d11", "d10", "d9", "d8", "d7", "d6", "d5", "d4", "d3", "d2"]);
  assert.equal(columns.Done.total, 12);
  assert.deepEqual(columns.Cancel.cards.map((a) => a.title), ["annulée"]);
  assert.deepEqual(columns.TODO.cards.map((a) => a.title), ["oubliée"]);
  assert.equal(columns.TODO.total, 1);
});

test("toutes les actions d'un statut terminé, la plus récente d'abord", () => {
  const actions = [
    { title: "a", status: "Done", date: "2026-10-01" }, { title: "b", status: "Done", date: "2026-10-03" }, { title: "c", status: "Cancel", date: "2026-10-05" },
  ];
  assert.deepEqual(allOfStatus(actions, "Done").map((a) => a.title), ["b", "a"]);
});

test("le nombre d'actions en cours, en tout ou d'une personne, et son libellé", () => {
  const actions = [
    { status: "TODO", persons: [{ id: "p/jean" }] },
    { status: "WaitingFor", persons: [{ id: "p/jean" }, { id: "p/marie" }] },
    { status: "Done", persons: [{ id: "p/jean" }] },
    { status: "Progress", persons: [{ id: "p/marie" }] },
  ];
  assert.equal(openCount(actions), 3);
  assert.deepEqual(actionsOf(actions, "p/jean").map((a) => a.status), ["TODO", "WaitingFor", "Done"]);
  assert.deepEqual(actionsOf(actions, "p/marie").map((a) => a.status), ["WaitingFor", "Progress"]);
  assert.equal(openCount(actionsOf(actions, "p/jean")), 2);
});

test("le retard commence le jour qui suit la date, et se compte en jours", () => {
  const todo = { status: "TODO", date: "2026-10-26" };
  assert.equal(lateDays(todo, "2026-10-25"), 0); // à venir
  assert.equal(lateDays(todo, "2026-10-26"), 0); // le jour même : pas encore en retard
  assert.equal(lateDays(todo, "2026-10-27"), 1);
  assert.equal(lateDays(todo, "2026-10-29"), 3);
});

test("les jours de retard sont des jours calendaires, malgré un changement de mois ou d'heure", () => {
  assert.equal(lateDays({ status: "Progress", date: "2026-10-30" }, "2026-11-02"), 3);
  assert.equal(lateDays({ status: "WaitingFor", date: "2026-10-24" }, "2026-10-27"), 3); // le changement d'heure est le 25
  assert.equal(lateDays({ status: "TODO", date: "2025-12-30" }, "2026-01-02"), 3);
});

test("une action faite ou annulée n'est jamais en retard, même très ancienne", () => {
  for (const status of ["Done", "Cancel"]) {
    assert.equal(lateDays({ status, date: "2020-01-01" }, "2026-10-27"), 0);
    assert.equal(isLate({ status, date: "2020-01-01" }, "2026-10-27"), false);
  }
});

test("une action est en retard quand elle a au moins un jour de retard", () => {
  assert.equal(isLate({ status: "TODO", date: "2026-10-26" }, "2026-10-26"), false);
  assert.equal(isLate({ status: "TODO", date: "2026-10-26" }, "2026-10-27"), true);
});

test("à faire aujourd'hui : en cours, et datée du jour", () => {
  assert.equal(isDueToday({ status: "TODO", date: "2026-10-27" }, "2026-10-27"), true);
  assert.equal(isDueToday({ status: "Progress", date: "2026-10-27" }, "2026-10-27"), true);
  assert.equal(isDueToday({ status: "Done", date: "2026-10-27" }, "2026-10-27"), false);
  assert.equal(isDueToday({ status: "Cancel", date: "2026-10-27" }, "2026-10-27"), false);
  assert.equal(isDueToday({ status: "TODO", date: "2026-10-26" }, "2026-10-27"), false); // déjà en retard
  assert.equal(isDueToday({ status: "TODO", date: "2026-10-28" }, "2026-10-27"), false); // demain
});

test("le libellé du retard dit le nombre de jours", () => {
});

test("le nombre d'actions en retard dans une liste", () => {
  const actions = [
    { status: "TODO", date: "2026-10-20" },
    { status: "Progress", date: "2026-10-26" },
    { status: "TODO", date: "2026-10-27" },
    { status: "Done", date: "2020-01-01" },
  ];
  assert.equal(lateCount(actions, "2026-10-27"), 2);
  assert.equal(lateCount([], "2026-10-27"), 0);
});

test("la bannière a deux pastilles : les actions à faire (TODO) et les actions en cours (toutes les étapes d'entre TODO et Done)", () => {
  const actions = [
    { status: "TODO", date: "2026-11-02" }, { status: "TODO", date: "2026-11-05" },
    { status: "WaitingFor", date: "2026-11-02" }, { status: "Done", date: "2026-11-01" },
  ];
  assert.deepEqual(countChips(actions, "2026-11-02", STATUSES), [
    { kind: "todo", text: "2 actions à faire", empty: false },
    { kind: "progress", text: "1 action en cours", empty: false },
  ]);
  assert.deepEqual(countChips([{ status: "Progress", date: "2026-11-02" }], "2026-11-02", STATUSES).map((c) => c.text), ["0 action à faire", "1 action en cours"]);
});

test("avec les étapes du CRM : une étape à soi compte « en cours », et une action au statut disparu compte « à faire » (sa colonne)", () => {
  const custom = ["TODO", "À chiffrer", "Devis envoyé", "Done", "Cancel"];
  const actions = [{ status: "À chiffrer", date: "2026-11-05" }, { status: "Devis envoyé", date: "2026-11-05" }, { status: "Étape disparue", date: "2026-11-05" }, { status: "Cancel", date: "2026-11-05" }];
  assert.deepEqual(countChips(actions, "2026-11-02", custom).map((c) => c.text), ["1 action à faire", "2 actions en cours"]);
});

test("chaque pastille dit combien de ses actions sont en retard", () => {
  const actions = [{ status: "TODO", date: "2026-10-20" }, { status: "TODO", date: "2026-11-02" }, { status: "Progress", date: "2026-10-30" }, { status: "Progress", date: "2026-11-02" }];
  assert.deepEqual(countChips(actions, "2026-11-02", STATUSES).map((c) => c.text), ["2 actions à faire · 1 en retard", "2 actions en cours · 1 en retard"]);
});

// --- Le filtre du Kanban par projets : des projets cochés, cumulables ; aucun coché : tous ---

const SITE = "p/site";
const MOBILE = "p/mobile";
const filterActions = [
  { title: "A", project_id: SITE },
  { title: "B", project_id: MOBILE },
  { title: "C", project_id: null },
  { title: "D", project_id: SITE },
];
const titles = (actions) => actions.map((a) => a.title);

test("sans projet coché, toutes les actions sont montrées", () => {
  assert.deepEqual(titles(visibleActions(filterActions, new Set())), ["A", "B", "C", "D"]);
});

test("un projet coché ne laisse que ses actions ; plusieurs projets cochés s'additionnent", () => {
  assert.deepEqual(titles(visibleActions(filterActions, new Set([SITE]))), ["A", "D"]);
  assert.deepEqual(titles(visibleActions(filterActions, new Set([SITE, MOBILE]))), ["A", "B", "D"]);
});

test("une action sans projet n'est montrée que quand aucun projet n'est coché", () => {
  assert.equal(titles(visibleActions(filterActions, new Set([SITE, MOBILE]))).includes("C"), false);
  assert.equal(titles(visibleActions(filterActions, new Set())).includes("C"), true);
});

test("cliquer un projet le coche, le recliquer le décoche, sans toucher aux autres", () => {
  const one = toggleProject(new Set(), SITE);
  const two = toggleProject(one, MOBILE);
  assert.deepEqual([...two], [SITE, MOBILE]);
  assert.deepEqual([...toggleProject(two, SITE)], [MOBILE]);
  assert.deepEqual([...one], [SITE]); // l'ensemble d'origine n'est pas modifié
});

test("un projet supprimé n'est plus coché", () => {
  const projects = [{ id: MOBILE }];
  assert.deepEqual([...keptProjects(new Set([SITE, MOBILE]), projects)], [MOBILE]);
  assert.deepEqual([...keptProjects(new Set([SITE]), projects)], []);
});

test("une nouvelle action reprend le projet filtré, seulement s'il n'y en a qu'un", () => {
  assert.equal(projectForNewAction(new Set([SITE])), SITE);
  assert.equal(projectForNewAction(new Set()), null);
  assert.equal(projectForNewAction(new Set([SITE, MOBILE])), null);
});

test("la recherche d'une entreprise : le nom contient la recherche, sans compter majuscules ni accents", () => {
  const companies = [{ title: "Société Générale" }, { title: "Acme" }];
  assert.deepEqual(filterCompanies(companies, "societe").map((c) => c.title), ["Société Générale"]);
  assert.deepEqual(filterCompanies(companies, " ").map((c) => c.title), ["Société Générale", "Acme"]);
});

test("les actions en cours d'une personne : la plus en retard d'abord ; les terminées n'y sont pas", () => {
  const actions = [
    { title: "demain", status: "TODO", date: "2026-10-27" },
    { title: "finie", status: "Done", date: "2026-10-01" },
    { title: "vieille", status: "WaitingFor", date: "2026-10-10" },
  ];
  assert.deepEqual(openByUrgency(actions).map((a) => a.title), ["vieille", "demain"]);
});

test("l'urgence d'un groupe d'actions : combien en retard, combien à faire aujourd'hui", () => {
  const actions = [
    { status: "TODO", date: "2026-10-20" }, { status: "Progress", date: "2026-10-25" },
    { status: "TODO", date: "2026-10-26" }, { status: "Done", date: "2026-10-01" }, { status: "TODO", date: "2026-10-30" },
  ];
  assert.deepEqual(urgencyOf(actions, "2026-10-26"), { late: 2, today: 1 });
});

test("une ligne de l'historique d'une action", () => {
  assert.equal(changeLabel({ field: "status", before: "TODO", after: "Progress" }), "Statut : TODO → Progress");
  assert.equal(changeLabel({ field: "date", before: "2026-10-20", after: "2026-10-27" }), "Date : 2026-10-20 → 2026-10-27");
  assert.equal(changeLabel({ field: "created", before: "", after: "TODO · 2026-10-20" }), "Créée (TODO · 2026-10-20)");
});

test("recherche d'actions : un mot du titre ou de la description, une personne, une entreprise ; tout s'ajoute", () => {
  const actions = [
    { title: "Devis Élan", description: "", persons: [{ id: "p/jean", company: "Acme" }] },
    { title: "Appel", description: "parler du DEVIS", persons: [{ id: "p/paul", company: "NODATA" }] },
    { title: "Relance", description: "", persons: [{ id: "p/jean", company: "Acme" }, { id: "p/paul", company: "Globex" }] },
    { title: "Idée", description: "", persons: [] },
  ];
  const titles = (list) => list.map((a) => a.title);
  assert.deepEqual(titles(searchActions(actions, {})), ["Devis Élan", "Appel", "Relance", "Idée"]);
  assert.deepEqual(titles(searchActions(actions, { query: "devis" })), ["Devis Élan", "Appel"]);
  assert.deepEqual(titles(searchActions(actions, { query: "devis el" })), ["Devis Élan"]);
  assert.deepEqual(titles(searchActions(actions, { person: "p/jean" })), ["Devis Élan", "Relance"]);
  assert.deepEqual(titles(searchActions(actions, { person: "p/paul" })), ["Appel", "Relance"]);  // au moins une de ses personnes
  assert.deepEqual(titles(searchActions(actions, { company: "NODATA" })), ["Appel", "Idée"]);  // une action sans personne est dans NODATA
  assert.deepEqual(titles(searchActions(actions, { company: "Globex" })), ["Relance"]);
  assert.deepEqual(titles(searchActions(actions, { query: "devis", person: "p/jean" })), ["Devis Élan"]);
});

test("les tags du CRM : ceux de ses actions, chacun une fois, par ordre alphabétique", () => {
  const actions = [{ tags: ["Urgent", "Salon"] }, { tags: ["urgent"] }, {}];
  assert.deepEqual(actionTags(actions), ["Salon", "Urgent"]);
});

test("filtrer par tags : une action reste si elle porte au moins un des tags cochés, sans compter la casse", () => {
  const actions = [{ title: "A", tags: ["Urgent"] }, { title: "B", tags: ["Salon"] }, { title: "C" }];
  const titles = (list) => list.map((a) => a.title);
  assert.deepEqual(titles(searchActions(actions, { tags: new Set() })), ["A", "B", "C"]);
  assert.deepEqual(titles(searchActions(actions, { tags: new Set(["urgent"]) })), ["A"]);
  assert.deepEqual(titles(searchActions(actions, { tags: new Set(["Urgent", "Salon"]) })), ["A", "B"]);
});

test("le lundi de la semaine d'un jour, et les jours qui suivent", () => {
  assert.equal(weekStart("2026-10-28"), "2026-10-26"); // un mercredi
  assert.equal(weekStart("2026-10-26"), "2026-10-26"); // le lundi
  assert.equal(weekStart("2026-11-01"), "2026-10-26"); // le dimanche
  assert.equal(addDays("2026-10-26", 7), "2026-11-02");
  assert.equal(addDays("2026-10-26", -1), "2026-10-25");
  assert.equal(addDays("2026-03-28", 2), "2026-03-30"); // changement d'heure
});

test("ma semaine : En retard, puis lundi → dimanche, les actions en cours seulement", () => {
  const actions = [
    { title: "vieille", status: "TODO", date: "2026-10-20" },
    { title: "lundi", status: "Progress", date: "2026-10-26" },
    { title: "dimanche", status: "WaitingFor", date: "2026-11-01" },
    { title: "finie", status: "Done", date: "2026-10-27" },
    { title: "après", status: "TODO", date: "2026-11-02" },
    { title: "lundi 2", status: "TODO", date: "2026-10-26" },
  ];
  const columns = weekColumns(actions, "2026-10-26");
  assert.deepEqual(columns.map((c) => c.key), ["late", "2026-10-26", "2026-10-27", "2026-10-28", "2026-10-29", "2026-10-30", "2026-10-31", "2026-11-01"]);
  assert.deepEqual(columns[0].cards.map((a) => a.title), ["vieille"]);
  assert.deepEqual(columns[1].cards.map((a) => a.title), ["lundi", "lundi 2"]);
  assert.deepEqual(columns[2].cards, []);
  assert.deepEqual(columns[7].cards.map((a) => a.title), ["dimanche"]);
});

// Les mêmes cas que le domaine Python (tests/domain/test_crm.py) : la règle du retard est écrite deux fois, ici et là.
const lateCases = JSON.parse(readFileSync(new URL("./late-cases.json", import.meta.url), "utf8"));

test("la règle du retard donne les mêmes résultats que celle du serveur, sur les mêmes cas", () => {
  for (const c of lateCases) {
    const action = { status: c.status, date: c.date };
    assert.equal(lateDays(action, c.today), c.late_days, JSON.stringify(c));
    assert.equal(isDueToday(action, c.today), c.due_today, JSON.stringify(c));
  }
});

test("colonne en cours : les actions classées à la main d'abord (par rang), puis les autres par date", () => {
  const actions = [
    { id: "a", status: "TODO", date: "2026-10-01" },
    { id: "b", status: "TODO", date: "2026-10-03", rank: 2 },
    { id: "c", status: "TODO", date: "2026-10-05", rank: 1 },
    { id: "d", status: "TODO", date: "2026-10-02" },
    { id: "e", status: "Done", date: "2026-10-01", rank: 1 },
    { id: "f", status: "Done", date: "2026-10-09" },
  ];
  const [todo, , , done] = boardColumns(actions, STATUSES);
  assert.deepEqual(todo.cards.map((a) => a.id), ["c", "b", "a", "d"]);
  assert.deepEqual(done.cards.map((a) => a.id), ["f", "e"]); // une colonne terminée reste par date : la plus récente d'abord
});

const STATUSES = ["TODO", "Progress", "WaitingFor", "Done", "Cancel"];

test("les colonnes suivent les statuts du CRM ; une action au statut disparu est rangée dans la première colonne", () => {
  const custom = ["TODO", "À chiffrer", "Devis envoyé", "Done", "Cancel"];
  const actions = [
    { id: "a", status: "À chiffrer", date: "2026-10-03" }, { id: "b", status: "Étape disparue", date: "2026-10-01" },
    { id: "c", status: "TODO", date: "2026-10-02" }, { id: "d", status: "Done", date: "2026-10-01" },
  ];
  const columns = boardColumns(actions, custom);
  assert.deepEqual(columns.map((c) => [c.status, c.cards.map((a) => a.id), c.total]), [
    ["TODO", ["b", "c"], 2], ["À chiffrer", ["a"], 1], ["Devis envoyé", [], 0], ["Done", ["d"], 1], ["Cancel", [], 0],
  ]);
});

test("les étapes d'un CRM sont les statuts d'entre TODO et Done, et chaque changement donne la liste à envoyer au serveur", () => {
  const custom = ["TODO", "À chiffrer", "Devis envoyé", "Done", "Cancel"];
  assert.deepEqual(stepsOf(custom), ["À chiffrer", "Devis envoyé"]);
  assert.deepEqual(stepsOf(["TODO", "Done", "Cancel"]), []);
  assert.deepEqual(addStep(custom, "Signé"), [{ name: "À chiffrer", was: "À chiffrer" }, { name: "Devis envoyé", was: "Devis envoyé" }, { name: "Signé" }]);
  assert.deepEqual(renameStep(custom, "Devis envoyé", "Devis parti"), [{ name: "À chiffrer", was: "À chiffrer" }, { name: "Devis parti", was: "Devis envoyé" }]);
  assert.deepEqual(removeStep(custom, "À chiffrer"), [{ name: "Devis envoyé", was: "Devis envoyé" }]);
});

test("déplacer une étape : comme une colonne du Kanban, avant l'étape visée ; rien si elle ne bouge pas", () => {
  const custom = ["TODO", "A", "B", "C", "Done", "Cancel"];
  assert.deepEqual(moveStep(custom, 2, 0).map((s) => s.name), ["C", "A", "B"]);
  assert.deepEqual(moveStep(custom, 0, 3).map((s) => s.name), ["B", "C", "A"]);
  assert.deepEqual(moveStep(custom, 0, 2).map((s) => s.name), ["B", "A", "C"]);
  assert.equal(moveStep(custom, 1, 1), null);
  assert.equal(moveStep(custom, 1, 2), null);
});

test("la place d'une carte lâchée compte parmi les autres cartes de la colonne : la sienne est retirée, puis remise à cette place", () => {
  assert.deepEqual(orderedWith(["a", "b", "c"], "c", 0), ["c", "a", "b"]);
  assert.deepEqual(orderedWith(["a", "b", "c"], "a", 2), ["b", "c", "a"]); // après les deux autres
  assert.deepEqual(orderedWith(["a", "b"], "x", 1), ["a", "x", "b"]); // une carte venue d'une autre colonne
  assert.deepEqual(orderedWith(["a", "b"], "a", 99), ["b", "a"]);
  assert.deepEqual(orderedWith([], "x", 0), ["x"]);
});

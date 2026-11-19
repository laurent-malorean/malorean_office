// Les échéances, communes au CRM (la date d'une action) et au Kanban (l'échéance d'une carte) : combien de jours de
// retard, et ce que dit la pastille. Des jours calendaires : le changement d'heure ne les décale pas.

const DAY_MS = 86_400_000;
const dayNumber = (day) => Math.floor(Date.UTC(Number(day.slice(0, 4)), Number(day.slice(5, 7)) - 1, Number(day.slice(8, 10))) / DAY_MS);

// De combien de jours `date` est passée à `day` : 0 le jour même et avant.
export const daysPast = (date, day) => (date < day ? dayNumber(day) - dayNumber(date) : 0);

export const lateLabel = (days) => `En retard de ${days} jour${days > 1 ? "s" : ""}`;

// La pastille d'une échéance : « late » (en retard), « today » (à faire aujourd'hui) ou « later » (la date) ; rien sans
// échéance. closed : l'élément est terminé, il garde sa date mais n'est jamais en retard.
export function dueFlag(date, day, closed = false) {
  if (!date) return null;
  const late = closed ? 0 : daysPast(date, day);
  if (late) return { kind: "late", text: lateLabel(late) };
  if (!closed && date === day) return { kind: "today", text: "À faire aujourd'hui" };
  return { kind: "later", text: date };
}

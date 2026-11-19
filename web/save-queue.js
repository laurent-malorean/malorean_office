// File d'enregistrement : les tâches (enregistrer, relire) passent l'une après l'autre, dans l'ordre. Une tâche qui
// échoue (coupure, session expirée…) est signalée par report, et la file continue : la tâche suivante part quand même.

export function saveQueue(report) {
  let last = Promise.resolve();
  return (task) => {
    last = last.then(task).catch(report);
    return last;
  };
}

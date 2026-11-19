// Les enregistrements d'un tableau Kanban, geste par geste : chacun part à son tour, dans l'ordre. Règles, pour ne rien perdre
// de ce qui est fait à l'écran :
// - sans réponse du serveur (coupure), le geste reste en tête et repart avec le geste suivant (kept) ;
// - refusé par le serveur (changé ailleurs, valeur refusée), la file est vidée — ce qui suivait reposait sur un état périmé — et
//   l'écran relit le tableau (refused) ;
// - la file vidée, l'écran est prévenu (saved) : il relit le tableau (commentaire signé, description mise en forme…).
// changes compte les gestes : une relecture demandée avant un geste ne doit pas défaire ce geste.

export function pendingSaves({ kept, refused, saved }) {
  const queue = [];
  let running = null;
  let changes = 0;

  // Envoie les gestes ; rend ce qu'il faut dire à l'écran une fois la file arrêtée (elle ne l'est plus quand il l'apprend).
  async function drain() {
    while (queue.length) {
      try {
        await queue[0]();
        queue.shift();
      } catch (error) {
        if (!error.status) return () => kept(error); // le geste reste : il repartira avec le suivant
        queue.length = 0;
        return () => refused(error);
      }
    }
    return saved;
  }

  function flush() {
    running ??= drain().then((tell) => {
      running = null;
      return tell();
    });
    return running;
  }

  return {
    // Un geste : une fonction qui enregistre (elle lit l'état de l'écran au moment de partir).
    run(op) {
      changes += 1;
      queue.push(op);
      return running ? running.then(flush) : flush();
    },
    get pending() {
      return queue.length > 0 || running !== null;
    },
    get changes() {
      return changes;
    },
  };
}
